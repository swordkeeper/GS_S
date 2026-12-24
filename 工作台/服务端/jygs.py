"""仅手动 POST 触发单日查询。子进程输出通过管道直接返回页面。"""
import json
import os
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
    if not node:
        return {"error": "找不到 Node.js，请安装 Node.js 20 或更高版本后重启工作台。"}, 503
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
    env = os.environ.copy()
    modules = ROOT / "node_modules"
    packages = ("playwright", "playwright-core")
    if not any((modules / name).exists() for name in packages):
        modules = Path(node).parent.parent / "node_modules"
        env["NODE_PATH"] = str(modules)
    if not all((modules / name / "index.js").is_file() for name in packages):
        return {"error": "Playwright 依赖不完整，请在「其他程序/韭研公社」目录执行 npm ci --ignore-scripts。"}, 503
    try:
        proc = subprocess.run([node, "query.js", key], cwd=ROOT, env=env,
                              capture_output=True, timeout=270, creationflags=jobs.HIDDEN)
        result = json.loads(proc.stdout)
        if proc.returncode or result.get("date") != key:
            return {"error": result.get("error", "查询失败，请重试。")}, 502
        return result, 200
    except subprocess.TimeoutExpired:
        return {"error": "查询超时，请重试。"}, 504
    except (OSError, ValueError):
        return {"error": "无法运行查询，请检查 Node.js 和浏览器。"}, 502
