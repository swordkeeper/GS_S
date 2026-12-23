"""A click reserves one slot. An independent worker owns it until Codex exits."""
import ctypes
import json
import os
import re
import shutil
import sqlite3
import subprocess
import sys
import uuid
from contextlib import contextmanager
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
STATE = ROOT / "private" / "workbench"
KEYS = ("premarket", "opening", "update", "compare", "midday", "closing")
HIDDEN = getattr(subprocess, "CREATE_NO_WINDOW", 0)
BEIJING = timezone(timedelta(hours=8))


def now():
    return datetime.now(BEIJING).isoformat(timespec="seconds")


def definitions():
    config = json.loads((ROOT / "config.json").read_text("utf-8-sig"))
    file = ROOT / config["manual_tasks"]
    items = json.loads(file.read_text("utf-8-sig"))["tasks"]
    tasks = {t["key"]: t for t in items}
    if len(items) != len(KEYS) or set(tasks) != set(KEYS) or not all(t[k].strip() for t in items for k in ("name","prompt","time","description")):
        raise ValueError("请核对管理/手动任务.json")
    for item in items:
        if "opens" in item and not re.fullmatch(r"(?:[01]\d|2[0-3]):[0-5]\d", item["opens"]):
            raise ValueError("按钮开放时间应为 HH:MM")
    return tasks


def button_lock(task, stamp):
    earliest = task.get("opens")
    if earliest and stamp[11:16] < earliest:
        return earliest+" 开放"
    return ""


def daily_states(stamp, rows):
    # Button availability is independent of the research evidence cutoff.
    tasks = definitions()
    states = {key: {"block":button_lock(tasks[key], stamp)} for key in KEYS}
    completed = {"已完成","已入库","无新增","已有记录"}
    partial = {"部分完成","待核交付","待补资料"}
    for row in rows:
        state = states.get(row["task"])
        status = row["status"]
        if state is None or status not in completed | partial:
            continue
        if "result" not in state:
            state["result"] = dict(hm=row["ended"][11:16], status=status, partial=status in partial)
    return states


def cli():
    return os.environ.get("GS_CODEX") or shutil.which("codex.exe" if os.name == "nt" else "codex")


def alive(pid):
    if not pid:
        return False
    if os.name == "nt":
        kernel = ctypes.WinDLL("kernel32", use_last_error=True)
        kernel.OpenProcess.restype = ctypes.c_void_p
        handle = kernel.OpenProcess(0x100000, False, pid)
        if not handle:
            return ctypes.get_last_error() == 5
        try:
            return kernel.WaitForSingleObject(ctypes.c_void_p(handle), 0) == 258
        finally:
            kernel.CloseHandle(ctypes.c_void_p(handle))
    try:
        os.kill(pid, 0)
        return True
    except ProcessLookupError:
        return False


class Busy(Exception):
    pass


class Runs:
    def __init__(self, folder=STATE):
        folder.mkdir(parents=True, exist_ok=True)
        self.path = folder / "runs.sqlite3"
        with self.db() as db:
            db.executescript("""
                CREATE TABLE IF NOT EXISTS runs(
                    id TEXT PRIMARY KEY, task TEXT, started TEXT, ended TEXT,
                    worker INTEGER, child INTEGER, status TEXT, message TEXT);
                CREATE UNIQUE INDEX IF NOT EXISTS single_job ON runs((1)) WHERE ended IS NULL;
            """)

    @contextmanager
    def db(self):
        db = sqlite3.connect(self.path, timeout=8)
        db.row_factory = sqlite3.Row
        try:
            with db:
                yield db
        finally:
            db.close()

    def recover(self, db):
        row = db.execute("SELECT * FROM runs WHERE ended IS NULL").fetchone()
        if row and not alive(row["worker"]) and not alive(row["child"]):
            db.execute("UPDATE runs SET status='中断', ended=?, message=? WHERE id=?",
                       (now(), "执行进程已退出。请先核对项目记录再决定是否重试。", row["id"]))

    def history(self, limit=100):
        with self.db() as db:
            db.execute("BEGIN IMMEDIATE")
            self.recover(db)
            return [dict(r) for r in db.execute(
                "SELECT id,task,started,ended,status,message FROM runs ORDER BY rowid DESC LIMIT ?", (limit,))]

    def today(self, day):
        # No history limit: retrying a step must not erase an earlier result.
        with self.db() as db:
            return [dict(r) for r in db.execute(
                "SELECT task,status,ended FROM runs WHERE substr(started,1,10)=? AND ended IS NOT NULL "
                "ORDER BY rowid DESC", (day,))]

    def start(self, key, request_id, spawn=subprocess.Popen):
        if key not in KEYS or uuid.UUID(request_id).hex != request_id:
            raise ValueError("无效的任务请求")
        with self.db() as db:
            db.execute("BEGIN IMMEDIATE")
            self.recover(db)
            if db.execute("SELECT 1 FROM runs WHERE id=?", (request_id,)).fetchone():
                return
            if db.execute("SELECT 1 FROM runs WHERE ended IS NULL").fetchone():
                raise Busy("已有任务正在运行，请等待结束。")
            stamp = now()
            locked = button_lock(definitions()[key], stamp)
            if locked:
                raise Busy("该按钮于北京时间 "+locked+"。")
            proc = spawn([sys.executable, "-B", str(Path(__file__).resolve()), request_id],
                         cwd=ROOT, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                         stderr=subprocess.DEVNULL, creationflags=HIDDEN)
            db.execute("INSERT INTO runs VALUES(?,?,?,NULL,?,NULL,'启动中','正在检查本机环境')",
                       (request_id, key, stamp, proc.pid))

    def progress(self, rid, status, message, child=None):
        with self.db() as db:
            db.execute("UPDATE runs SET status=?,message=?,child=COALESCE(?,child) WHERE id=? AND ended IS NULL",
                       (status,message,child,rid))

    def finish(self, rid, status, message):
        with self.db() as db:
            db.execute("UPDATE runs SET ended=?,status=?,message=? WHERE id=? AND ended IS NULL",
                       (now(), status, message[:24000], rid))

    def execute(self, rid):
        # The parent holds the write transaction until it has saved this worker's PID.
        with self.db() as db:
            db.execute("BEGIN IMMEDIATE")
            row = db.execute("SELECT * FROM runs WHERE id=? AND worker=? AND ended IS NULL",
                             (rid, os.getpid())).fetchone()
        if not row:
            return
        output = self.path.parent / (rid + ".txt")
        try:
            key = row["task"]
            if key == "update":
                from collect import update
                return self.finish(rid, *update(row, lambda *args: self.progress(rid,*args)))
            import cycle
            stamp = row["started"]
            day = stamp[:10]
            blocked = cycle.boundary(key, stamp)
            if blocked:
                return self.finish(rid, *blocked)
            before = cycle.evidence(key,day)
            old_pdfs = set(cycle.pdf_dir().rglob("*.pdf"))
            exe = cli()
            if not exe:
                return self.finish(rid, "失败", "找不到 Codex CLI，请重新安装或检查 PATH。")
            login = subprocess.run([exe, "login", "status"], capture_output=True, timeout=20, creationflags=HIDDEN)
            if login.returncode:
                return self.finish(rid, "失败", "请先在本机登录 Codex 后重试。")
            task = definitions()[row["task"]]
            prompt = cycle.instruction(key, stamp, task)
            args = [exe, "exec", "--ephemeral", "--no-subagents",
                    "--approve-for-me", "--web-search", "live", "-c", "sandbox_workspace_write.network_access=true",
                    "--color", "never", "-o", str(output), "-"]
            env = dict(os.environ, PYTHONUTF8="1", PYTHONDONTWRITEBYTECODE="1")
            env.pop("CODEX_THREAD_ID", None)
            env["PATH"] = str(Path(sys.executable).parent) + os.pathsep + env.get("PATH", "")
            # Supply an identity only for this worker if the machine has none.
            for role in ("AUTHOR", "COMMITTER"):
                if subprocess.run(["git", "var", f"GIT_{role}_IDENT"], cwd=ROOT, env=env,
                                  capture_output=True, timeout=10, creationflags=HIDDEN).returncode:
                    env.setdefault(f"GIT_{role}_NAME", "Codex")
                    env.setdefault(f"GIT_{role}_EMAIL", "codex@localhost")
            with self.db() as db:
                db.execute("BEGIN IMMEDIATE")
                proc = subprocess.Popen(args, cwd=ROOT, env=env, stdin=subprocess.PIPE, stdout=subprocess.DEVNULL,
                                        stderr=subprocess.DEVNULL, creationflags=HIDDEN)
                db.execute("UPDATE runs SET child=?,status='执行中',message='Codex 正在执行，关闭页面不会中断任务。' WHERE id=?",
                           (proc.pid, rid))
            proc.communicate(prompt.encode("utf8"))
            answer = output.read_text("utf-8-sig").strip() if output.exists() else ""
            if proc.returncode or not answer:
                self.finish(rid, "失败", f"Codex 未返回完整结果（退出码 {proc.returncode}）。请检查网络、登录、用量及工作区权限，重试前核对档案。")
            else:
                self.finish(rid, *cycle.outcome(key,day,answer,before,old_pdfs))
        except Exception as exc:
            self.finish(rid, "失败", f"执行异常（{type(exc).__name__}）。请检查任务定义、Codex 和本机权限。")
        finally:
            output.unlink(missing_ok=True)


if __name__ == "__main__":
    Runs().execute(sys.argv[1])
