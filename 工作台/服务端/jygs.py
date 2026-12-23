"""仅手动 POST 触发单日查询。子进程输出通过管道直接返回页面。"""
import json
import shutil
import subprocess
import sys
import threading
from datetime import date
from pathlib import Path

import jobs

ROOT = jobs.ROOT / "其他程序" / "韭研公社"
PAGES = {"/jygs": ("index.html", "text/html; charset=utf-8"),
         "/jygs.js": ("page.js", "text/javascript; charset=utf-8"),
         "/jygs.css": ("page.css", "text/css; charset=utf-8")}
_lock = threading.Lock()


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
    if not _lock.acquire(blocking=False):
        return {"error": "已有查询正在进行，请先完成登录或关闭查询窗口。"}, 409
    try:
        proc = subprocess.run([node, "query.js", day.isoformat()], cwd=ROOT,
                              capture_output=True, timeout=270, creationflags=jobs.HIDDEN)
        result = json.loads(proc.stdout)
        if proc.returncode or result.get("date") != data["date"]:
            return {"error": result.get("error", "查询失败，请重试。")}, 502
        return result, 200
    except subprocess.TimeoutExpired:
        return {"error": "查询超时，请重试。"}, 504
    except (OSError, ValueError):
        return {"error": "无法运行查询，请检查 Node.js 和浏览器。"}, 502
    finally:
        _lock.release()
