"""Return validated article and comment media directly in memory."""
import base64, io, urllib.request, urllib.parse
from lxml import html
from PIL import Image

LIMIT=24*1024*1024
FORMATS={"JPEG":"jpg","PNG":"png","GIF":"gif","WEBP":"webp"}
PLACEHOLDER="〔原文图片〕"

class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self,*args,**kwargs):
        return None

def public_image(url):
    u=urllib.parse.urlsplit(url)
    if u.scheme!="https" or u.netloc not in ("mmbiz.qpic.cn","mmbiz.qlogo.cn","mmbiz.qpic.com","wx.qlogo.cn"):
        raise ValueError("非微信图片地址")
    req=urllib.request.Request(url,headers={"Referer":"https://mp.weixin.qq.com/"})
    with urllib.request.build_opener(NoRedirect()).open(req,timeout=8) as r:
        data=r.read(LIMIT+1)
    return data

def article_images(url,title,expected):
    """Only accept a 1:1 sequence from the canonical article. Never follow a challenge."""
    if not expected or not url.startswith("https://mp.weixin.qq.com/s?"):return []
    try:
        with urllib.request.build_opener(NoRedirect()).open(url,timeout=6) as resp:
            raw=resp.read(5*1024*1024)
        page=html.fromstring(raw.decode("utf-8","replace"))
        headings=page.xpath('//*[@id="activity-name"]')
        clean=lambda x:"".join(x.split())
        if len(headings)!=1 or clean(headings[0].text_content())!=clean(title):return []
        links=[e.get("data-src") or e.get("src") for e in page.xpath('//*[@id="js_content"]//img')]
        if len(links)!=expected:return []
        return [(v or "").replace("http://","https://",1) for v in links]
    except Exception:
        return []

def store_image(aid,raw):
    if not 0<len(raw)<=LIMIT:raise ValueError("图片文件大小异常")
    with Image.open(io.BytesIO(raw)) as im:
        if im.format not in FORMATS or min(im.size)<5 or im.width*im.height>60000000:
            raise ValueError("不支持的图片")
        ext=FORMATS[im.format]
        im.verify()
    with Image.open(io.BytesIO(raw)) as im:im.load()
    return raw

def collect(aid,s,read,article_url=""):
    # read("capture") returns just the selected UI element, never the full window.
    s=dict(s)
    targets=s.pop("targets",[])
    if not targets:return s
    out=[];fail=[]
    body=[t for t in targets if t["area"]=="body"]
    links={}
    if any(not t.get("url") for t in body):
        urls=article_images(article_url,s.get("title",""),len(body))
        links=dict(zip((t["index"] for t in body),urls))
    for t in targets:
        area=t["area"];index=t["index"]
        if area not in ("body","comment"):raise ValueError("未知图片位置")
        seq=s["body" if area=="body" else "labels"]
        desc=("正文" if area=="body" else "留言")+"图片"
        try:
            if not 0<=index<len(seq):raise ValueError("位置变化")
            name=None
            url=t.get("url") or (links.get(index) if area=="body" else None)
            if url:
                try:
                    name=store_image(aid,public_image(url))
                except Exception:
                    # A failed download still gets a rendered copy if the image is visible.
                    pass
            method="原图"
            if not name:
                token=t["token"]
                reply=read("capture",aid+"|"+token)
                if reply.get("mode")!="pixels" or reply.get("token")!=token or reply.get("aid")!=aid:
                    raise ValueError("无法确认图片位置")
                name=store_image(aid,base64.b64decode(reply["png"],validate=True))
                method="留言画面" if t.get("card") else "页面截图"
            out.append(dict(area=area,index=index,file=name,method=method))
        except InterruptedError:raise
        except (ValueError,KeyError,OSError) as e:
            fail.append(desc+f"（位置 {index+1}）未保存")
    s.update(assets=out,media_errors=fail)
    return s

