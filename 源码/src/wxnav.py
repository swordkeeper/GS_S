import base64, json, os, re, subprocess, time, sys
from pathlib import Path
import wxdata
from wxdata import identity, key, ended, publication
ROOT=Path(sys.executable).parent if getattr(sys,"frozen",False) else Path(__file__).resolve().parent
EXE=Path(getattr(sys,"_MEIPASS",ROOT))/"WeChatReader.exe"
class DiscoveryError(RuntimeError):
    pass


def select_profile(profiles, known):
    """List selection only. Every opened article still must pass Biz and author checks."""
    candidates={}
    index=index_cards(known,{})
    for p in profiles:
        if not p.get("cards") or not p.get("name") or not p.get("profile") or not p.get("hwnd"):
            continue
        if p["other"]:
            continue
        # At most one hit per distinct archived article. Captions can omit dates.
        hits=set()
        for card in p["cards"]:
            k=key(card_title(card))
            ids=index.get(k,set())
            if len(ids)==1:
                hits.update(ids)
        priority=2 if p["match"] else 1 if len(hits)>=2 else 0
        candidates[p["hwnd"],p["profile"]]=(priority,p)
    if not candidates:
        if any(p.get("other") for p in profiles):
            raise DiscoveryError("公众号与文章库不符，请切换到 GS_S 文章列表。")
        raise DiscoveryError("未找到列表，请在电脑版微信阅读器打开 GS_S 公众号文章列表并保持可见。")
    best=max(rank for rank,_ in candidates.values())
    matches=[p for rank,p in candidates.values() if rank==best]
    if len(matches)!=1:
        raise DiscoveryError("发现多个候选列表，请只保留一个 GS_S 公众号列表。")
    p=matches[0]
    if best==0:
        # A long gap can put every known post below the first screen. Do not choose
        # a random account. Only accept an all-new dated list as a provisional source.
        latest=max(item["day"] for item in known.values())
        dates=[key(card_title(c))[0] for c in p["cards"]]
        if not all(day>latest for day in dates):
            raise DiscoveryError("暂不能匹配列表，请向下加载几篇已入库的旧文后重试。")
    return p,best


def discover(db,known,progress=print):
    from project_settings import archive_biz
    biz=archive_biz(db)
    proc=subprocess.run([str(EXE),"discover","0",""],cwd=ROOT,
                        env=dict(os.environ,GS_PROFILE_BIZ=biz),capture_output=True,timeout=40)
    if proc.returncode or not proc.stdout:
        raise DiscoveryError("微信阅读组件未正常退出。")
    result=json.loads(proc.stdout.decode("utf-8-sig"))
    if result.get("mode")!="discovery":
        raise DiscoveryError("微信列表识别中断，请保持列表可见后重试。")
    profile,rank=select_profile(result["profiles"],known)
    wxdata.configure(biz,profile)
    reader=Reader(progress)
    reader.hwnd=str(profile["hwnd"])
    reader.profile_hwnd=reader.hwnd
    progress(("列表仅含新日期，打开后核对原文来源。","已匹配历史文章，入库前逐篇核对来源。","已匹配公众号链接，入库前逐篇核对来源。")[rank])
    return reader


class Reader:
    def __init__(self,progress=print):
        self.hwnd="0"
        self.profile_hwnd=None
        self.progress=progress

    def _run(self,cmd,arg):
        if cmd=="open":arg=base64.b64encode(arg.encode()).decode()
        h=self.profile_hwnd if cmd=="home" else self.hwnd
        if not h:return {"mode":"wait"}
        p=subprocess.run([str(EXE),cmd,h,arg],cwd=ROOT,env=dict(os.environ,GS_PROFILE_NAME=wxdata.PROFILE["name"],GS_PROFILE_BIZ=wxdata.BIZ,GS_PROFILE_KEY=wxdata.PROFILE["profile"]),capture_output=True,timeout=40)
        if p.returncode or not p.stdout:raise RuntimeError("微信阅读组件未正常退出")
        return json.loads(p.stdout.decode("utf-8-sig"))

    def __call__(self,cmd,arg=""):
        paused=False
        while True:
            a=self._run(cmd,arg)
            if a["mode"]!="background":break
            if not paused:
                self.progress("等待微信阅读器回到前台。切回刚才的微信窗口后自动继续，无需重新启动。")
                paused=True
            time.sleep(1.2)
        if paused:self.progress("微信已回到前台，继续当前任务。")
        if a["mode"]=="error":
            if a["error"]=="用户停止":raise InterruptedError("用户停止")
            raise RuntimeError(a["error"])
        if a.get("hwnd"):self.hwnd=str(a["hwnd"])
        if a["mode"]=="profile":self.profile_hwnd=self.hwnd
        return a

TRANSIENT={"等待作者标识","页面正在切换","等待目录加载","列表已改变","文章卡片已变化"}

class PageTimeout(RuntimeError):pass

def observe(read):
    # A read can safely be retried. Do not repeat a click or close on an unknown outcome.
    try:return read("read")
    except subprocess.TimeoutExpired:return {"mode":"wait"}
    except RuntimeError as err:
        if str(err) in TRANSIENT:return {"mode":"wait"}
        raise

def wait_for(read,mode,aid=None,*,title=None,returning=False,progress=print):
    # Poll counts deliberately exclude time spent in the background.
    last="wait";stable=0;previous=None
    for n in range(46):
        time.sleep(.58 if n<8 else 1.0)
        s=observe(read)
        last=s["mode"]
        if mode=="profile":
            if last=="profile" and s.get("cards"):return s
            if returning and n in (3,12,28) and last!="profile":
                progress("关闭文章后还未看到目录，重新定位原阅读器的第一个标签。")
                try:read("home")
                except subprocess.TimeoutExpired:pass
                except RuntimeError as exc:
                    if str(exc) not in TRANSIENT:raise
            elif n in (7,22):
                progress("公众号目录加载中，保持等待。")
            continue
        if last=="article":
            current=identity(s)[0]
            if aid and aid!=current:
                if n==2:progress(f"页面仍在切换，等待文章 ID {aid}，暂不保存。")
                continue
            if title and key(title)[1]!=key(s.get("title",""))[1]:
                # The document name can lag the actual heading/URL by several frames.
                fingerprint=(current,s.get("title"),s.get("date"))
                stable=stable+1 if previous==fingerprint else 1
                previous=fingerprint
                if not aid or stable<3 or not s.get("body") or not s.get("date"):continue
                day,_=key(title)
                try:published=publication(s,None)[0]
                except ValueError:continue
                if day and day!=published:continue
                progress("标题显示有差异，原文 ID、发布日期已匹配。")
            if title and not s.get("body") and n<8:continue
            return s
        if title and last=="profile" and n>=8:
            raise PageTimeout("仍停留在资料页")
    if mode=="profile":raise PageTimeout("等待GS_S目录超时")
    raise PageTimeout("未等到匹配的文章，未写入其他文章的数据")

def read_snapshot(read,s):
    aid,_=identity(s)
    best=s;score=(-1,);last=None;stale=0;scrolled=0
    for _ in range(100):
        if identity(s)[0]!=aid:raise RuntimeError("文章发生切换")
        labels=s["labels"]
        rank=(ended(s),len(labels),len(s.get("body",[])),len(s.get("targets",[])))
        if rank>=score:best=s;score=rank
        if ended(s) and s.get("body"):break
        stale=stale+1 if labels==last else 0;last=labels
        try:
            if s.get("folds",0):
                if stale>=4:break
                if stale in (0,2):read("expand",aid)
            elif stale>=2:
                if scrolled>=3:break
                read("more",aid);scrolled+=1;stale=0
        except RuntimeError as err:
            if str(err) not in TRANSIENT and str(err)!="不适用的文章操作":raise
        s=wait_for(read,"article",aid)
    return best

def card_title(card):return re.split(r"\s阅读\s*[\d万+]+",card)[0].strip()

def index_cards(records,ready):
    lookup={}
    for a in list(records.values())+list(ready.values()):
        title=key(a["title"])[1]
        for k in ((a["day"],title),("",title)):
            lookup.setdefault(k,set()).add(a["aid"])
    return lookup

def choose(profile,index,skip,seen):
    # Prefer known archive gaps on the currently loaded page, still accepting new posts.
    unknown=None
    for card in profile["cards"]:
        title=card_title(card);k=key(title)
        if not title:continue
        ids=index.get(k,set())
        direct=(profile.get("links") or {}).get(card)
        aid=direct or (next(iter(ids)) if len(ids)==1 else None)
        if aid in skip or (not aid and ids and ids<=skip):continue
        if (aid or k) in seen:continue
        if aid:return card,aid
        if unknown is None:unknown=(card,None)
    return unknown

def tail(page):
    return tuple(key(card_title(x)) for x in page["cards"][-5:])

def describe(page):
    cards=page["cards"]
    oldest=key(card_title(cards[-1]))[0] or card_title(cards[-1])[:24]
    return f"已加载 {len(cards)} 篇，末篇 {oldest}"

def reached_archive(profile,index,known):
    # More than one batch of new posts may have appeared since the last run.
    for card in profile["cards"]:
        link=(profile.get("links") or {}).get(card)
        if (link in known if link else index.get(key(card_title(card)))):return True
    return False

def next_page(read,s,visited,progress):
    # Visible rows may be virtualized, or the app can reset the list on tab return.
    # A changed tail matters even when the total card count stays the same.
    before=tail(s)
    if before in visited:raise PageTimeout("目录在已读区间循环，未发现更早文章")
    visited.add(before)
    progress(f"继续向下加载历史文章。{describe(s)}")
    attempts=(("next",3),("wheel",3),("pane",3),("pagedown",3),("end",5),
              ("wheel",5),("next",5),("pane",6),("wheel",7),("end",10))
    for i,(cmd,polls) in enumerate(attempts):
        if i==5:progress("目录末篇暂未变化，继续滚动并等待微信加载。")
        try:
            read(cmd)
        except subprocess.TimeoutExpired:pass
        except RuntimeError as exc:
            if str(exc) not in TRANSIENT:raise
        for _ in range(polls):
            time.sleep(.65)
            page=observe(read)
            if page["mode"]!="profile" or not page.get("cards"):continue
            current=tail(page)
            if current==before or current in visited:continue
            # Ignore transient truncated snapshots during a reload.
            if len(page["cards"])<len(s["cards"]) and current[-1] in before:continue
            progress("已翻页，"+describe(page))
            return page
    raise PageTimeout("滚动后未见更早文章，可能已到末尾或微信未继续加载")

def back_to_profile(read,aid,progress):
    # Close the verified article once. Ctrl+1 is used only if the normal return fails.
    for n in range(6):
        try:
            reply=read("return",aid)
            if reply["mode"]=="ok":break
        except subprocess.TimeoutExpired:
            progress("关闭响应较慢，先检查目录，不重复关闭标签。")
            break
        except RuntimeError as exc:
            if str(exc) not in TRANSIENT:raise
        # The adapter did not send Ctrl+W. Rebind only to the matching document.
        time.sleep(.8)
        page=observe(read)
        if page["mode"]=="profile" and page.get("cards"):return page
        if page["mode"]=="article" and identity(page)[0]!=aid:
            raise RuntimeError("标签已切换，未关闭其他文章")
    else:raise PageTimeout("找不到刚才的文章标签，未关闭其他页面")
    try:return wait_for(read,"profile",returning=True,progress=progress)
    except PageTimeout:
        progress("仍在等公众号目录。请切回「GS_S」文章列表，识别到列表后自动继续。")
        # A slow tab restore or manual login can take minutes. Only watch until
        # the profile is back. STOP and Esc still work, and no more keys are sent.
        while True:
            time.sleep(2)
            page=observe(read)
            if page["mode"]=="profile" and page.get("cards"):return page

def open_article(read,card,expected,progress):
    title=card_title(card)
    for attempt in range(3):
        try:
            r=read("open",card)
        except RuntimeError as exc:
            if str(exc) not in TRANSIENT:raise
            r={"mode":"changed"}
        except subprocess.TimeoutExpired:
            r={"mode":"wait"}
        if r["mode"]!="changed":
            try:
                return wait_for(read,"article",expected,title=title,progress=progress)
            except PageTimeout as exc:
                # Retry the card only if the original list is definitely still active.
                page=observe(read)
                if page["mode"]!="profile" or not page.get("cards"):raise
        else:page=wait_for(read,"profile",progress=progress)
        matches=[v for v in page["cards"] if key(card_title(v))==key(title)]
        if len(matches)!=1:break
        card=matches[0]
        if attempt<2:progress("微信卡片刚刷新，重新定位并打开。")
    return None

