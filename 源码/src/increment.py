"""Append the latest public GS_S posts directly to the portable reading database."""
import datetime as dt
import hashlib
import io
import json
import os
import re
import sqlite3
import tempfile
import time
import zipfile
from contextlib import closing
from pathlib import Path

import wxnav as nav
import wxdata
import wximages
from wxdata import ended, identity, key, now, publication, raw_entries, short
from assets import media_writer, Pictures, js, require

SOURCE="微信增量"
class Retry(Exception):pass

def prepare(read,s):
    aid,url=identity(s)
    title=short(s.get("title",""))
    day,clock=publication(s,None)
    if not title or not any(x.strip() for x in s["body"]):
        raise Retry("尚未读到标题或正文")
    media=wximages.collect(aid,s,read,url)
    if media.get("media_errors"):
        raise Retry("、".join(media["media_errors"]))
    assets={}
    for a in media.get("assets",[]):
        assets.setdefault((a["area"],a["index"]),[]).append(a)
    pics=Pictures()
    def take(area,index,seq=None):
        return [pics.add(item["file"],item["method"],seq) for item in assets.pop((area,index),[])]
    top=None
    blocks=[]
    for i,text in enumerate(s["body"]):
        pos=s.get("body_top",[])
        y=pos[i] if i<len(pos) else None
        images=take("body",i)
        if text==wximages.PLACEHOLDER:
            if not images:raise Retry("正文图片尚未加载")
        elif text.strip():
            if y is not None and y==top and blocks and "text" in blocks[-1]:
                blocks[-1]["text"]+=text
            else:blocks.append({"text":text})
        blocks.extend({"image":p} for p in images)
        top=y
    if not blocks:raise Retry("正文未就绪")
    if s.get("folds"):raise Retry("留言折叠未展开")
    label=next((t for t in s["labels"] if re.fullmatch(r"留言\s*\d+",t)),None)
    expected=int(label[2:]) if label else None
    rows=[];root=None
    for e in raw_entries(s):
        n=e["seq"]
        imgs=take("comment",e["label_index"],n)
        nick,region,shown,text=e["nick"],e["region_or_role"],e["time_display"],e["text"]
        if re.fullmatch(r"(?:\d{4}年)?\d+月\d+日",region or ""):
            fields=(e["raw"].split("，",2)+[""])
            nick,shown,text=fields[:3]
            region=""
        if not imgs and text.strip() in ("","[图片]","【图片】"):
            raise Retry(f"第 {n} 条留言图片未保存")
        indent=e.get("indent_px")
        if indent is None or indent<24:root=n
        parent=root if root!=n else None
        rows.append((aid,n,parent,indent,nick,region,shown,int(e["author"]),e["likes"],text,
                     js(imgs),e["raw"],None))
    if assets:raise Retry("有图片位置暂时无法确定")
    if expected and not rows:raise Retry("微信显示有留言，尚未读到内容")
    if rows and not ended(s):raise Retry("留言尚未加载到底")
    note=""
    if expected is not None and expected!=len(rows):
        note=f"微信标注 {expected} 条，实际保存 {len(rows)} 条"
    state="partial" if note else ("ok" if rows else "silent")
    blob=pics.pack()
    if blob:
        with zipfile.ZipFile(io.BytesIO(blob)) as z:
            require(z.testzip() is None and len(z.namelist())==len(pics.items), "图片包校验失败")
    post=(aid,day,clock,title,url,SOURCE,s.get("captured") or now(),state,expected,len(rows),
          len(pics.items),note,js(blocks),None,blob)
    # Determine account identity and author flags before masking display text.
    post=tuple(wxdata.alias(v) if j in (3,11,12,13) else v for j,v in enumerate(post))
    rows=[tuple(wxdata.alias(v) if j in (4,5,6,9,11) else v for j,v in enumerate(row)) for row in rows]
    return post,rows

def merge_thread(db,aid,old,post,rows):
    # Keep permanent sequence numbers even if WeChat reorders the thread.
    from collections import defaultdict,deque
    def key(row,parent):
        return parent,row[4],row[7],row[9],tuple(im["sha256"] for im in json.loads(row[10]))
    known=defaultdict(deque)
    last=0
    for row in db.execute("SELECT post_id,seq,parent_seq,indent_px,nick,region,shown,author,likes,text,images,raw_label,timestamp FROM comments WHERE post_id=? ORDER BY seq",(aid,)):
        known[key(row,row[2])].append(row[1])
        last=max(last,row[1])
    def media(blob):
        if not blob:return {}
        with zipfile.ZipFile(io.BytesIO(blob)) as z:return {n:z.read(n) for n in z.namelist()}
    items=media(old[4])
    incoming=media(post[14])
    added=[];mapping={None:None}
    for row in rows:
        parent=mapping[row[2]]
        matches=known[key(row,parent)]
        if matches:
            mapping[row[1]]=matches.popleft()
            continue
        last+=1
        mapping[row[1]]=last
        images=json.loads(row[10])
        for j,im in enumerate(images):
            data=incoming[im["file"]]
            if hashlib.sha256(data).hexdigest()!=im["sha256"]:raise Retry("留言图片需重试")
            name=f"comments/added_{last}_{j}"+Path(im["file"]).suffix
            require(name not in items,"图片路径冲突")
            items[name]=data
            im["file"]=name
        added.append((aid,last,parent,*row[3:10],js(images),*row[11:]))
    return added,items

def persist(db, post, rows):
    """One atomic transaction per post. Never rebuild or replace the archive."""
    aid=post[0]
    with media_writer(db, aid, post[1]) as save, db:
        db.execute("BEGIN IMMEDIATE")
        old=db.execute("SELECT source,state,comment_count,body,media_zip FROM posts WHERE id=?",(aid,)).fetchone()
        if old:
            if old[0]!=SOURCE or not rows:return False
            if isinstance(old[4], str):
                old=(*old[:4],db.execute("SELECT data FROM shard.media WHERE id=?", (aid,)).fetchone()[0])
            rows,items=merge_thread(db,aid,old,post,rows)
            if not rows:return False
            previous_expected=db.execute("SELECT expected FROM posts WHERE id=?",(aid,)).fetchone()[0]
            combined=Pictures()
            combined.items=items
            db.execute("""UPDATE posts SET captured=?,state=?,expected=?,comment_count=?,image_count=?,
                          note=?,media_zip=? WHERE id=?""",
                       (post[6],post[7],post[8],old[2]+len(rows),len(items),post[11],save(combined.pack()),aid))
        else:
            db.execute("""INSERT INTO posts(id,day,clock,title,url,source,captured,state,expected,comment_count,
                          image_count,note,body,extra_text,media_zip) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",(*post[:14],save(post[14])))
        db.executemany("""INSERT INTO comments(post_id,seq,parent_seq,indent_px,nick,region,shown,author,likes,text,
                          images,raw_label,timestamp) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?)""",rows)
        require(db.execute("SELECT count(*) FROM comments WHERE post_id=?",(aid,)).fetchone()[0]==len(rows)+(old[2] if old else 0),
                "留言条数核对失败")
        info={k:json.loads(v) for k,v in db.execute("SELECT key,value FROM info")}
        def plus(k,n):info[k]=info.get(k,0)+n
        if not old:
            for k in ("posts","downloads","new"):plus(k,1)
            info["end"]=max(info["end"],post[1])
            info["start"]=min(info["start"],post[1])
            plus("images",post[10])
        else:
            plus(old[1],-1)
            if old[1]=="partial":
                plus("mismatches",-1)
                plus("shortfall",-max(0,(previous_expected or 0)-old[2]))
            plus("images",sum(len(json.loads(r[10])) for r in rows))
        plus(post[7],1)
        plus("comments",len(rows))
        plus("with_comments",int(bool(rows) and not (old and old[2])))
        plus("author",sum(r[7] for r in rows))
        plus("comment_images",sum(len(json.loads(r[10])) for r in rows))
        if post[7]=="partial":
            plus("mismatches",1)
            plus("shortfall",max(0,post[8]-len(rows)-(old[2] if old else 0)))
        info["built"]=now()
        db.executemany("INSERT OR REPLACE INTO info(key,value) VALUES (?,?)",[(k,js(v)) for k,v in info.items()])
    return True

def archive(db):
    require(db.execute("PRAGMA user_version").fetchone()[0] in (1,2),"不能识别阅读库版本")
    rows=db.execute("SELECT id,day,title,source,state,comment_count FROM posts ORDER BY day DESC,clock DESC,id DESC")
    known={}
    cutoff=(dt.date.fromisoformat(now()[:10])-dt.timedelta(days=7)).isoformat()
    for aid,day,title,source,state,count in rows:
        known[aid]=dict(aid=aid,day=day,title=title,
                retry=(source==SOURCE and state=="silent" and count==0 and day>=cutoff))
    require(known,"阅读库为空，请检查数据库")
    return known

def log(msg):
    print(msg,flush=True)

def collect(db,read,interval=5,progress=log,refresh=False):
    known=archive(db)
    latest=next(iter(known.values()))["day"]
    index=nav.index_cards(known,{})
    skip={aid for aid,item in known.items() if not item["retry"]}
    if refresh:
        skip.difference_update(a for a,v in known.items() if v["day"]==latest)
    seen=set();visited=set()
    written=failed=0
    page=read("start")
    if page["mode"] not in ("article","profile"):
        raise RuntimeError("请先在微信阅读器首个标签打开GS_S 公众号文章列表，再启动更新。")
    single=page["mode"]=="article"
    if not single and not page.get("cards"):page=nav.wait_for(read,"profile",progress=progress)
    while True:
        if single:
            article=page
            if refresh:skip.discard(identity(article)[0])
        else:
            # Only consider the new end of the timeline. Previously imported
            # posts without visible comments must not trigger a full rescan.
            eligible=[];past=False
            for card in page["cards"]:
                day,_=key(nav.card_title(card))
                if day and day<latest:
                    past=True
                    ids=index.get(key(nav.card_title(card)),set())
                    if not (ids-skip):continue
                eligible.append(card)
            candidate=nav.choose(dict(page,cards=eligible),index,skip,seen)
            if not candidate:
                if past or nav.reached_archive(page,index,known):break
                page=nav.next_page(read,page,visited,progress)
                continue
            card,expected=candidate
            seen.add(expected or key(nav.card_title(card)))
            progress("正在打开 "+nav.card_title(card))
            article=nav.open_article(read,card,expected,progress)
            if article is None:
                failed+=1
                progress("该文章暂未打开，留待下次更新。")
                page=nav.wait_for(read,"profile",progress=progress)
                continue
        aid=identity(article)[0]
        seen.add(aid)
        if aid not in skip:
            try:
                snapshot=nav.read_snapshot(read,article)
                post,rows=prepare(read,snapshot)
                require(post[0]==aid,"微信文章发生变化，未保存")
                if persist(db,post,rows):
                    written+=1
                    progress(f"已入库 {post[1]}《{post[3]}》，留言及回复 {len(rows)} 条，图片 {post[10]} 张。"+post[11])
                skip.add(aid)
            except Retry as exc:
                failed+=1
                progress(f"{exc}，下次再试。")
        if single:break
        page=nav.back_to_profile(read,aid,progress)
        visited.clear()
        time.sleep(interval)
    progress(f"更新完成，写入 {written} 篇，待重试 {failed} 篇。已打开的阅读网页可按 F5 刷新。")
    return written,failed

def backup_archive(path, folder):
    """Save a consistent copy of each database before update, including every image shard."""
    with closing(sqlite3.connect(path.resolve().as_uri()+"?mode=ro",uri=True)) as db:
        refs={r[0] for r in db.execute("SELECT DISTINCT media_zip FROM posts WHERE typeof(media_zip)='text' AND media_zip<>''")}
    files=[path,*sorted((path.parent/"图片库").glob("*.sqlite3"))]
    if not refs.issubset({p.stem for p in files[1:]}):
        raise ValueError("图片月库不完整，请先恢复缺失文件。")
    folder.mkdir(parents=True,exist_ok=False)
    for src in files:
        dest=folder/src.relative_to(path.parent)
        dest.parent.mkdir(exist_ok=True)
        with closing(sqlite3.connect(src.resolve().as_uri()+"?mode=ro",uri=True)) as db, closing(sqlite3.connect(dest)) as copy:
            db.backup(copy)
            if copy.execute("PRAGMA quick_check").fetchone()[0]!="ok":
                raise ValueError("备份完整性检查失败。")


def run(path,status=False,probe=False):
    require(nav.EXE.is_file(),"微信阅读组件未打包")
    mode="ro" if status or probe else "rw"
    with closing(sqlite3.connect(path.resolve().as_uri()+"?mode="+mode,uri=True,timeout=15)) as db:
        db.execute("PRAGMA foreign_keys=ON")
        known=archive(db)
        log(f"现有 {len(known)} 篇，最近发表日期 {next(iter(known.values()))['day']}。")
        if status:return 0
        try:reader=nav.discover(db,known,log)
        except nav.DiscoveryError as exc:
            log(str(exc))
            return 3
        if probe:return 0
        log("请保持微信阅读器在前台。按住 Esc 可以停止，已入库内容会保留。")
        token=hashlib.sha256(str(path.resolve()).casefold().encode()).hexdigest()[:22]
        lock=Path(tempfile.gettempdir())/("GS_S-"+token+".lock")
        try:fd=os.open(lock,os.O_RDWR|os.O_CREAT|os.O_EXCL|os.O_TEMPORARY)
        except OSError as exc:raise RuntimeError("已有更新正在运行，或暂时无法锁定任务。") from exc
        try:
            from project_settings import ROOT
            folder=ROOT/"private"/"workbench"/"backups"/dt.datetime.now(wxdata.TZ).strftime("%Y-%m-%dT%H-%M-%S_%f")
            log("正在备份主库和图片月库。")
            try:backup_archive(path,folder)
            except (ValueError,sqlite3.Error,OSError):
                log("备份失败，请检查主库、图片月库和磁盘空间。未启动写入。")
                return 4
            log("备份完成 "+folder.name)
            count,failed=collect(db,reader,refresh=True)
            return 2 if failed else 0
        finally:os.close(fd)
