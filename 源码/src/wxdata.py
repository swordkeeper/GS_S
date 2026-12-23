import datetime as dt
import re
from urllib.parse import parse_qs,urlsplit,urlencode
from project_settings import display
PROFILE={"name":"GS_S","biz":"demo","profile":"demo"}
BIZ=PROFILE["biz"]
def configure(biz,profile):
    global BIZ,PROFILE
    PROFILE=dict(name=profile["name"],profile=profile["profile"],biz=biz)
    BIZ=biz
def alias(s):
    return display(s,PROFILE)
TZ=dt.timezone(dt.timedelta(hours=8))

def now():return dt.datetime.now(TZ).isoformat(timespec="seconds")

def identity(s):
    mid,idx,sn=(str(s.get(k,"")) for k in ("mid","idx","sn"))
    if s.get("biz")!=BIZ or not re.fullmatch(r"\d{5,15}",mid) or not re.fullmatch(r"[1-9]\d?",idx) or not re.fullmatch(r"[a-fA-F0-9]{32}",sn):
        raise ValueError("微信文章标识不完整")
    return mid+"-"+idx,"https://mp.weixin.qq.com/s?"+urlencode(dict(__biz=BIZ,mid=mid,idx=idx,sn=sn))

def linked_id(url):
    p=urlsplit(url)
    if p.hostname!="mp.weixin.qq.com" or p.path!="/s":raise ValueError("非微信原文链接")
    q={k:v[0] for k,v in parse_qs(p.query).items()}
    return identity(dict(q,biz=q.get("__biz")))[0]

def short(title):
    return re.sub(r"^(?:20\d\d[-./年]\d{1,2}[-./月]\d{1,2}日?\s*)+","",title.strip()).strip() or title.strip()

def key(title):
    m=re.match(r"^(20\d\d)[-./年](\d+)[-./月](\d+)",title)
    day="%s-%02d-%02d"%(m[1],int(m[2]),int(m[3])) if m else ""
    return day,re.sub(r"\s+","",alias(short(title))).casefold()

def publication(s,old):
    m=re.match(r"(\d{4})年(\d+)月(\d+)日\s+(\d+:\d+)",s.get("date",""))
    if m:return dt.date(int(m[1]),int(m[2]),int(m[3])).isoformat(),m[4]
    day=old["day"] if old else key(s["title"])[0]
    if not day:raise ValueError("未读取到发表日期")
    return dt.date.fromisoformat(day).isoformat(),""

def raw_entries(s):
    entries=[];xs=s.get("left",[]);labels=s["labels"]
    for i,n in enumerate(labels):
        if "，" not in n:continue
        nick,place,shown,said=(n.split("，",3)+[""]*3)[:4]
        # Keep original accessibility labels even when no text follows the timestamp.
        match=re.fullmatch(r"(.+?)，([^，]{0,32})，((?:\d+年)?\d+月\d+日|(?:\d+(?:秒钟?|分钟|小时|天)前)|前天|昨天|今天|刚刚|20\d\d[-./]\d+[-./]\d+)(?:，(.*))?",n,re.S)
        if match:nick,place,shown,said=match.groups()
        likes=None
        if labels[i+1:i+2]==["赞"] and len(labels)>i+2 and labels[i+2].isdigit():likes=int(labels[i+2])
        entries.append(dict(seq=len(entries)+1,label_index=i,raw=n,nick=nick,region_or_role=place,time_display=shown,
            text=said or "",author=place=="作者" and nick==PROFILE["name"],likes=likes,
            left_px=xs[i] if i<len(xs) else None))
    xs=[e["left_px"] for e in entries if e["left_px"] is not None]
    for e in entries:
        e["indent_px"]=e["left_px"]-min(xs) if e["left_px"] is not None else None
    return entries

def ended(s):
    return "已无更多数据" in s["labels"] and not s.get("folds") and any(re.fullmatch(r"留言\s*\d+",n) for n in s["labels"])

