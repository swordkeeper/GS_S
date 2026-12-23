"""Local-only read-only web reader. See build.ps1 for portable packaging."""
import argparse
import io
import json
import re
import sqlite3
import sys
import threading
import webbrowser
import zipfile
from contextlib import closing
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit, parse_qs
from urllib.request import urlopen

FROZEN = getattr(sys, "frozen", False)
BASE = Path(sys.executable).parent if FROZEN else Path(__file__).resolve().parent
from project_settings import config, local
DATABASE=local("database")
PORT=int(config()["reader_port"])
WEB = Path(__file__).with_name("reading.html")
STUDY = WEB.with_name("study.json")

def reader_page():
    body = WEB.read_text(encoding="utf-8")
    body = body.replace("/*STUDY_STYLE*/",WEB.with_name("study.css").read_text(encoding="utf-8"))
    body = body.replace("/*STUDY_SCRIPT*/",WEB.with_name("study.js").read_text(encoding="utf-8"))
    return body.encode("utf-8")
POST_KEY = r"(\d{5,15}-[1-9]\d?)"
MIME = {"png":"image/png","jpg":"image/jpeg","gif":"image/gif","webp":"image/webp"}

def encode(obj):
    return json.dumps(obj,ensure_ascii=False,separators=(",",":")).encode()

def connect(path):
    conn = sqlite3.connect(path.resolve().as_uri()+"?mode=ro",uri=True)
    conn.row_factory=sqlite3.Row
    return conn

def catalog(path):
    with closing(connect(path)) as db:
        info={r["key"]:json.loads(r["value"]) for r in db.execute("SELECT * FROM info")}
        posts=[dict(p) for p in db.execute("""SELECT id,day,clock,title,state,note,comment_count AS n,
              image_count AS images FROM posts ORDER BY day DESC,clock DESC,id DESC""")]
        return dict(info=info,posts=posts)

def get_post(db,aid):
    row=db.execute("""SELECT id,day,clock,title,url,source,captured,state,expected,comment_count,
                      image_count,note,body FROM posts WHERE id=?""",(aid,)).fetchone()
    if row is None:return None
    result=dict(row)
    result["body"]=json.loads(result["body"])
    result["comments"]=[]
    for r in db.execute("""SELECT seq,parent_seq,indent_px,nick,region,shown,author,likes,text,images
                               FROM comments WHERE post_id=? ORDER BY seq""",(aid,)):
        result["comments"].append(dict(dict(r),images=json.loads(r["images"])))
        if aid=="2247490392-1" and r["seq"]==11 and r["nick"]=="老王归来":
            result["comments"][-1]["author"]=0  # Reader question, answered by GS_S in #12.
    return result

def image(db,aid,key):
    row=db.execute("SELECT media_zip FROM posts WHERE id=?",(aid,)).fetchone()
    if not row or not row[0]:return None
    from assets import read_media
    with zipfile.ZipFile(io.BytesIO(read_media(db, aid, row[0]))) as z:
        if key not in z.namelist():return None
        return z.read(key)

def text_index(path):
    with closing(connect(path)) as db:
        posts={}
        for aid,title,day,body in db.execute("SELECT id,title,day,body FROM posts ORDER BY day DESC,clock DESC,id DESC"):
            posts[aid]=[(0,title+" "+day),(0,"\n".join(p["text"] for p in json.loads(body) if "text" in p))]
        for aid,n,nick,text in db.execute("SELECT post_id,seq,nick,text FROM comments ORDER BY post_id,seq"):
            posts[aid].append((n,nick+"  "+text))
    return posts

def search(index,q):
    q=q.strip().lower()
    if not q or len(q)>120:return []
    hits=[]
    for aid,rows in index.items():
        for n,text in rows:
            i=text.lower().find(q)
            if i>=0:
                hits.append(dict(id=aid,seq=n,snippet=("…" if i>13 else "")+text[max(0,i-13):i+len(q)+28]))
                break
    return hits

class Server(ThreadingHTTPServer):
    daemon_threads=True
    def __init__(self,path=DATABASE,port=PORT,study=STUDY):
        super().__init__(("127.0.0.1",port),Handler)
        self.path=path
        self.study=study.read_bytes() if study and study.is_file() else b"{}"
        self.url="http://127.0.0.1:"+str(self.server_port)
        self.version=None
        self.lock=threading.Lock()
        self.refresh()

    def refresh(self):
        stat=self.path.stat()
        key=(stat.st_mtime_ns,stat.st_size)
        with self.lock:
            if self.version!=key:
                self.catalog_bytes=encode(catalog(self.path))
                self.index=text_index(self.path)
                self.version=key

class Handler(BaseHTTPRequestHandler):
    def log_message(self,*args):pass

    def respond(self,raw,kind="application/json; charset=utf-8",code=200):
        self.send_response(code)
        self.send_header("Content-Type",kind)
        self.send_header("Content-Length",str(len(raw)))
        self.send_header("X-Content-Type-Options","nosniff")
        self.send_header("Referrer-Policy","no-referrer")
        self.send_header("Cross-Origin-Resource-Policy","same-origin")
        self.send_header("Cache-Control","no-store")
        self.send_header("Content-Security-Policy","default-src 'none'; img-src 'self' data:; style-src 'unsafe-inline'; script-src 'unsafe-inline'; connect-src 'self'; base-uri 'none'; frame-ancestors 'none'; form-action 'none'")
        self.end_headers()
        self.wfile.write(raw)

    def do_GET(self):
        try:self.route()
        except (ConnectionAbortedError,ConnectionResetError,BrokenPipeError):pass
        except Exception as exc:
            print("读取失败",exc,flush=True)
            self.respond(b'{"error":"read failed"}',code=500)

    def route(self):
        srv=self.server
        if self.headers.get("Host")!=urlsplit(srv.url).netloc or self.headers.get("Sec-Fetch-Site","none") not in ("none","same-origin"):
            return self.respond(b"{}",code=403)
        u=urlsplit(self.path)
        if u.path=="/":
            return self.respond(reader_page(),"text/html; charset=utf-8")
        if u.path=="/health":
            return self.respond(b'{"reader":"GS_S-local-v1"}')
        if u.path=="/api/study":
            return self.respond(srv.study)
        if u.path=="/api/catalog":
            srv.refresh()
            return self.respond(srv.catalog_bytes)
        if u.path=="/api/search":
            q=parse_qs(u.query).get("q",[""])[0]
            return self.respond(encode(search(srv.index,q)))
        post=re.fullmatch(r"/api/post/"+POST_KEY,u.path)
        img=re.fullmatch(r"/img/"+POST_KEY+r"/((?:body|comments/\d+)/\d+\.(png|gif|jpg|webp))",u.path)
        if post or img:
            with closing(connect(srv.path)) as db:
                if post:
                    data=get_post(db,post[1])
                    if data:return self.respond(encode(data))
                elif img:
                    data=image(db,img[1],img[2])
                    if data:return self.respond(data,MIME[img[3]])
        self.respond(b"{}",code=404)

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--update",action="store_true")
    parser.add_argument("--probe",action="store_true")
    parser.add_argument("--status",action="store_true")
    parser.add_argument("--check",action="store_true")
    parser.add_argument("--serve-only",action="store_true")
    parser.add_argument("--port",type=int,default=PORT)
    args=parser.parse_args()
    if not DATABASE.is_file():raise RuntimeError("未找到配置的数据库："+DATABASE.name)
    if args.update or args.status or args.probe:
        from increment import run
        return run(DATABASE,args.status,args.probe)
    if args.check:
        from assets import verify
        with closing(connect(DATABASE)) as db:verify(db)
        print("核验通过",catalog(DATABASE)["info"])
        return
    try:server=Server(DATABASE,args.port)
    except OSError:
        if args.serve_only:raise
        url="http://127.0.0.1:"+str(args.port)
        try:
            with urlopen(url+"/health",timeout=2) as f:
                known=f.read(60)==b'{"reader":"GS_S-local-v1"}'
        except OSError:known=False
        if known:
            webbrowser.open(url+"/")
            return
        server=Server(DATABASE,0)
    with server:
        print("GS_S · 本地阅读库",server.url+"/",flush=True)
        print("阅读期间请保留此窗口。关闭窗口即可停止本地网页服务。",flush=True)
        if not args.serve_only:webbrowser.open(server.url+"/")
        try:server.serve_forever()
        except KeyboardInterrupt:pass

if __name__=="__main__":
    if sys.stdout:sys.stdout.reconfigure(encoding="utf-8",errors="replace")
    try:sys.exit(main() or 0)
    except (Exception, KeyboardInterrupt) as exc:
        print("本次已停止，已入库的文章会保留。",exc)
        sys.exit(1)
