"""Read-only library. Never expose arbitrary filesystem paths or private configuration."""
import json
import re
import subprocess
import sys
import threading
import time
from pathlib import Path
from urllib.parse import unquote, urlsplit

from jobs import ROOT, HIDDEN

sys.path[:0] = [str(ROOT / "源码" / "src"), str(ROOT / "源码")]
import reader
import project_settings as settings
from export_study import snapshot

WEB = ROOT / "工作台" / "前端"
FORMATS = {".md", ".html", ".json", ".pdf", ".png", ".jpg", ".jpeg", ".tsv", ".txt",
           ".py", ".js", ".css", ".sql", ".cmd", ".ps1", ".cs", ".sha256", ".in"}
FOLDERS = {"知识节点", "输出", "管理", "展示", "源码", "工作台"}


def public(key):
    parts = key.split("/")
    if any(not s or s.startswith(".") or s in ("草稿", "vendor", "private") or ":" in s or "\\" in s for s in parts):
        return False
    return (key in ("README.md", "AGENTS.md", "打开工作台.cmd") or
            (parts[0] in FOLDERS and Path(key).suffix.lower() in FORMATS))


def safe_path(key):
    if not public(key):
        return None
    p = ROOT / key
    return p if p.resolve() == p and p.is_file() else None


class Index:
    def __init__(self):
        self.lock = threading.Lock()
        self.entries = {}
        self.updated = 0

    def files(self):
        with self.lock:
            if time.monotonic() - self.updated < 5 and self.entries:
                return self.entries
            # Include freshly produced research even before the local Git commit.
            res = subprocess.run(["git", "ls-files", "-z", "--cached", "--others", "--exclude-standard"],
                                 cwd=ROOT, capture_output=True, check=True, timeout=10, creationflags=HIDDEN)
            files = {}
            for key in res.stdout.decode("utf8").split("\0"):
                p = safe_path(key)
                if p:
                    files[key] = p.stat().st_size
            self.entries = files
            self.updated = time.monotonic()
            return files

    def overview(self):
        errors = []
        try:
            with reader.closing(reader.connect(settings.local("database"))) as db:
                count, last, comments, images = db.execute(
                    "SELECT count(*),max(day),sum(comment_count),sum(image_count) FROM posts").fetchone()
        except Exception:
            count = last = comments = images = None
            errors.append("原帖库暂不可读")
        try:
            from collect import matches
            configured = matches(settings.target(),settings.local("database"))
        except (OSError, ValueError, AttributeError,reader.sqlite3.Error):
            configured = False
        try:
            text = (settings.local("knowledge") / "总大脑.md").read_text("utf8")
            model = re.search(r"总大脑 · (M\d+)", text)[1]
            rules = int(re.search(r"(\d+) 条判断", text)[1])
            pending = re.search("已登记待核[：:](.*)", text)
        except Exception:
            model = rules = pending = None
            errors.append("知识摘要暂不可读")
        try:
            files = self.files()
        except (OSError, subprocess.SubprocessError):
            files = self.entries
            errors.append("无法刷新文件索引，请检查 Git")
        return dict(posts=count, last=last, comments=comments, images=images, configured=configured,
                    model=model, rules=rules, pending=pending[1].strip() if pending else "",
                    files=files, errors=errors)


class Library(reader.Handler):
    def route(self):
        u = urlsplit(self.path)
        if self.headers.get("Host") != urlsplit(self.server.url).netloc:
            return self.respond(b"{}", code=403)
        if u.path == "/favicon.ico":
            return self.document((WEB / "logo.svg").read_bytes(), "image/svg+xml")
        if u.path == "/":
            return self.respond(reader.reader_page(), "text/html; charset=utf-8")
        if u.path == "/api/study":
            src = settings.local("study")
            if src.is_file() and self.server.study_time != src.stat().st_mtime_ns:
                with self.server.lock:
                    self.server.study = reader.encode(snapshot(src))
                    self.server.study_time = src.stat().st_mtime_ns
            return self.respond(self.server.study)
        if u.path.startswith("/files/"):
            key = unquote(u.path[7:])
            p = safe_path(key) if key in self.server.indexer.files() else None
            if not p:
                return self.respond("资料不存在或不在公开目录内".encode(), "text/plain; charset=utf-8", 404)
            kind = {".html":"text/html; charset=utf-8", ".pdf":"application/pdf", ".png":"image/png",
                    ".jpg":"image/jpeg", ".jpeg":"image/jpeg"}.get(p.suffix.lower(), "text/plain; charset=utf-8")
            if p.suffix == ".md" and u.query != "raw":
                return self.document((WEB / "document.html").read_bytes(), "text/html; charset=utf-8")
            if kind.startswith("text/plain"):
                return self.respond(p.read_bytes(), kind)
            # Top-level PDF and image navigation comes from the control port.
            return self.document(p.read_bytes(), kind)
        if u.path in ("/vendor/marked.umd.js", "/document.js", "/style.css"):
            return self.document((WEB / u.path[1:]).read_bytes(),
                                 "text/css" if u.path.endswith("css") else "text/javascript")
        super().route()

    def document(self, body, kind):
        self.send_response(200)
        self.send_header("Content-Type", kind)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header("X-Content-Type-Options", "nosniff")
        if kind.startswith("text/html"):
            scripts = "'self' 'unsafe-inline'" if self.path.endswith(".html") else "'self'"
            self.send_header("Content-Security-Policy",
                f"default-src 'none'; img-src 'self' data:; style-src 'self' 'unsafe-inline'; script-src {scripts}; "
                "connect-src 'self'; base-uri 'none'; frame-ancestors 'none'; form-action 'none'")
        self.end_headers()
        self.wfile.write(body)


class ReadingServer(reader.Server):
    def __init__(self, port, indexer):
        # Lazy initialization lets the library remain available if the database is offline.
        reader.ThreadingHTTPServer.__init__(self, ("127.0.0.1", port), Library)
        self.path = settings.local("database")
        self.indexer = indexer
        self.url = f"http://127.0.0.1:{self.server_port}"
        self.lock = threading.Lock()
        self.version = self.study_time = None
        self.study = b"{}"
        self.index = {}
