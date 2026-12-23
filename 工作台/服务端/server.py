"""Loopback-only research console. No scheduler, no tasks on startup or GET."""
import json
import secrets
import threading
import webbrowser
import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.request import urlopen

import jobs
import jygs
from jobs import Runs, Busy, KEYS, cli, definitions, daily_states
from library import WEB, ReadingServer, Index, settings

STATIC = {"/": ("index.html", "text/html; charset=utf-8"), "/app.js": ("app.js", "text/javascript"),
          "/style.css": ("style.css", "text/css"), "/logo.svg": ("logo.svg", "image/svg+xml")}


class Control(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def reply(self, payload, status=200, kind="application/json; charset=utf-8"):
        if not isinstance(payload, bytes):
            payload = json.dumps(payload, ensure_ascii=False).encode()
        self.send_response(status)
        self.send_header("Content-Type", kind)
        self.send_header("Content-Length", str(len(payload)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Cross-Origin-Resource-Policy", "same-origin")
        self.send_header("Content-Security-Policy", "default-src 'self'; base-uri 'none'; object-src 'none'; frame-ancestors 'none'; form-action 'none'")
        self.end_headers()
        self.wfile.write(payload)

    def valid_host(self):
        return self.headers.get("Host") == self.server.origin[7:]

    def do_GET(self):
        s = self.server
        if not self.valid_host():
            return self.reply({}, 403)
        if self.path in jygs.PAGES:
            name, kind = jygs.PAGES[self.path]
            return self.reply((jygs.ROOT / name).read_bytes(), kind=kind)
        if self.path in STATIC:
            name, kind = STATIC[self.path]
            return self.reply((WEB / name).read_bytes(), kind=kind)
        if self.path == "/health":
            return self.reply({"service": "gs-s-console-v1", "root": s.identity})
        if self.headers.get("Sec-Fetch-Site", "same-origin") != "same-origin":
            return self.reply({}, 403)
        try:
            if self.path == "/api/jygs":
                return self.reply(dict(token=s.token, today=jobs.now()[:10]))
            if self.path == "/api/overview":
                data = s.indexer.overview()
                try:
                    items = definitions()
                    data["tasks"] = [dict(key=k, **{f:items[k].get(f) for f in ("name","time","opens","description")}) for k in KEYS]
                except Exception:
                    data["errors"].append("手动任务定义无效")
                data.update(token=s.token, library=s.library.url, cli=bool(cli()), time=jobs.now())
                return self.reply(data)
            if self.path == "/api/day":
                runs = s.runs.history()
                stamp = jobs.now()
                states = daily_states(stamp, s.runs.today(stamp[:10]))
                return self.reply(dict(time=stamp, states=states, runs=runs))
            if self.path == "/api/runs":
                return self.reply(s.runs.history())
        except Exception:
            return self.reply({"error": "读取失败，请检查资料和本机运行目录。"}, 500)
        self.reply({}, 404)

    def do_POST(self):
        s = self.server
        if (not self.valid_host() or self.headers.get("Origin") != s.origin or
                self.headers.get("X-GS-Token") != s.token or self.headers.get("Content-Type") != "application/json"):
            return self.reply({"error":"来源无效或服务已重启，请刷新页面。"}, 403)
        if self.path not in ("/api/runs", "/api/jygs"):
            return self.reply({}, 404)
        try:
            length = int(self.headers.get("Content-Length", "0"))
            if not 0 < length < 256:
                raise ValueError()
            data = json.loads(self.rfile.read(length))
            if self.path == "/api/jygs":
                result, status = jygs.query(data)
                return self.reply(result, status)
            if not isinstance(data,dict) or set(data) != {"task", "id"} or data["task"] not in KEYS or not isinstance(data["id"], str):
                raise ValueError()
            s.runs.start(data["task"], data["id"])
            self.reply({"id": data["id"]}, 202)
        except ConnectionError:
            return  # 原标签页已离开，无需再次向断开的连接写入错误响应。
        except Busy as exc:
            self.reply({"error": str(exc)}, 409)
        except (ValueError, TypeError, KeyError):
            self.reply({"error":"请求格式错误"}, 400)
        except Exception:
            self.reply({"error":"未能启动，请检查本机权限和运行记录。"}, 500)


def serve(port, launch):
    import hashlib
    identity = hashlib.sha256(str(WEB.resolve()).encode()).hexdigest()[:16]
    origin = f"http://127.0.0.1:{port}"
    try:
        control = ThreadingHTTPServer(("127.0.0.1", port), Control)
    except OSError:
        with urlopen(origin + "/health", timeout=2) as response:
            if json.load(response) != {"service":"gs-s-console-v1", "root":identity}:
                raise RuntimeError("工作台端口已被其他程序使用")
        if launch:
            webbrowser.open(origin)
        return
    with control:
        control.identity = identity
        control.origin = origin
        control.token = secrets.token_urlsafe(32)
        control.indexer = Index()
        control.runs = Runs()
        with ReadingServer(port + 1, control.indexer) as library:
            control.library = library
            threading.Thread(target=library.serve_forever, daemon=True).start()
            if launch:
                webbrowser.open(origin)
            try:
                control.serve_forever()
            finally:
                library.shutdown()


if __name__ == "__main__":
    serve(int(settings.config()["workbench_port"]), "--open" in sys.argv)
