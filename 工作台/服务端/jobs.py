"""A click reserves one slot. An independent worker owns it until Codex exits."""
import ctypes
import json
import os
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
KEYS = ("morning", "review", "noon", "close")
HIDDEN = getattr(subprocess, "CREATE_NO_WINDOW", 0)
BEIJING = timezone(timedelta(hours=8))


def now():
    return datetime.now(BEIJING).isoformat(timespec="seconds")


def definitions():
    config = json.loads((ROOT / "config.json").read_text("utf-8-sig"))
    file = ROOT / config["manual_tasks"]
    items = json.loads(file.read_text("utf-8-sig"))["tasks"]
    tasks = {t["key"]: t for t in items}
    if len(items) != 4 or set(tasks) != set(KEYS) or not all(t["prompt"].strip() and t["name"].strip() for t in items):
        raise ValueError("请核对管理/手动任务.json")
    return tasks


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
            proc = spawn([sys.executable, "-B", str(Path(__file__).resolve()), request_id],
                         cwd=ROOT, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                         stderr=subprocess.DEVNULL, creationflags=HIDDEN)
            db.execute("INSERT INTO runs VALUES(?,?,?,NULL,?,NULL,'启动中','正在检查本机环境')",
                       (request_id, key, now(), proc.pid))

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
            exe = cli()
            if not exe:
                return self.finish(rid, "失败", "找不到 Codex CLI，请重新安装或检查 PATH。")
            login = subprocess.run([exe, "login", "status"], capture_output=True, timeout=20, creationflags=HIDDEN)
            if login.returncode:
                return self.finish(rid, "失败", "请先在本机登录 Codex 后重试。")
            task = definitions()[row["task"]]
            prompt = (
                f"用户在北京时间 {row['started']} 手动点击了「{task['name']}」。只执行本次工作，"
                "不创建日程，不运行其他任务，不等待未来时点。先读 AGENTS.md，按规程检查 Git 与资料边界。"
                "下文钟点是研究参考时点，按点击当日与实际时间核实，不能倒填，不能重复提交。"
                "同日同任务已有正式结论只查缺失交付与新增证据。未到适用窗口或已错过封存窗口时解释原因。"
                "缺少采集配置时保留缺口并完成其余可做工作。不要泄露私有信息，不推送。"
                "最终用中文说明执行结果、缺口和项目相对路径链接。若整项跳过，首行写【跳过】。"
                f"可用的 Python 位于 {sys.executable}。\n" + task["prompt"]
            )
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
                self.finish(rid, "跳过" if answer.startswith("【跳过】") else "已返回", answer)
        except Exception as exc:
            self.finish(rid, "失败", f"执行异常（{type(exc).__name__}）。请检查任务定义、Codex 和本机权限。")
        finally:
            output.unlink(missing_ok=True)


if __name__ == "__main__":
    Runs().execute(sys.argv[1])
