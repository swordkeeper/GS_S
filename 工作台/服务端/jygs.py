"""仅手动 POST 触发单日查询。子进程输出通过管道直接返回页面。"""
import json
import shutil
import subprocess
import sys
import threading
from concurrent.futures import Future
from datetime import date
from pathlib import Path

import jobs

ROOT = jobs.ROOT / "其他程序" / "韭研公社"
PAGES = {"/jygs": ("index.html", "text/html; charset=utf-8"),
         "/jygs.js": ("page.js", "text/javascript; charset=utf-8"),
         "/jygs.css": ("page.css", "text/css; charset=utf-8")}
_lock = threading.Lock()
_active = {}


def query(data):
    if not isinstance(data, dict) or set(data) != {"date"}:
        raise ValueError()
    day = date.fromisoformat(data["date"])
    if day.isoformat() != data["date"] or data["date"] > jobs.now()[:10]:
        raise ValueError()
    if day.weekday() >= 5:
        return {"error": "所选日期为周末，请选择交易日。"}, 400
    runtime = Path(sys.executable).parents[1] / "node" / "bin" / "node.exe"
    node = str(runtime) if runtime.is_file() else shutil.which("node")
    if not node or not (ROOT / "node_modules/playwright/index.js").is_file():
        return {"error": "缺少 Node.js 或 Playwright，请查看其他程序下的韭研公社说明。"}, 503
    key = day.isoformat()
    with _lock:
        if _active and key not in _active:
            return {"error": f"{next(iter(_active))} 正在查询，请先完成该日查询或关闭登录窗口。"}, 409
        owner = key not in _active
        job = _active.setdefault(key, Future())
    if not owner:
        return job.result()
    try:
        result = _run(node, key)
    except Exception as exc:
        job.set_exception(exc)
        raise
    else:
        job.set_result(result)
        return result
    finally:
        with _lock:
            del _active[key]


def _run(node, key):
    try:
        proc = subprocess.run([node, "query.js", key], cwd=ROOT,
                              capture_output=True, timeout=270, creationflags=jobs.HIDDEN)
        result = json.loads(proc.stdout)
        if proc.returncode or result.get("date") != key:
            return {"error": result.get("error", "查询失败，请重试。")}, 502
        return result, 200
    except subprocess.TimeoutExpired:
        return {"error": "查询超时，请重试。"}, 504
    except (OSError, ValueError):
        return {"error": "无法运行查询，请检查 Node.js 和浏览器。"}, 502
