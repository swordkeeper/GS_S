"""Local update only. Use the same bundled reader as 展示/一键更新.cmd."""
import json
import os
import sqlite3
import subprocess
import sys
from contextlib import closing
from pathlib import Path
from urllib.parse import parse_qs, urlsplit
from uuid import uuid4

from jobs import ROOT, HIDDEN, STATE
sys.path.insert(0, str(ROOT / "源码" / "src"))
from project_settings import local, target


def readonly(path):
    return sqlite3.connect(path.resolve().as_uri()+"?mode=ro", uri=True, timeout=15)


def matches(data, path):
    if not isinstance(data, dict) or not all(isinstance(data.get(k), str) and data[k].strip()
                                             for k in ("name", "biz", "gh")):
        return False
    if any("\x00" in data[k] for k in ("name","biz","gh")):
        return False
    if not isinstance(data.get("aliases", []), list) or not all(isinstance(v, str) for v in data.get("aliases", [])):
        return False
    with closing(readonly(path)) as db:
        for url, in db.execute("SELECT url FROM posts ORDER BY day DESC LIMIT 20"):
            biz = parse_qs(urlsplit(url).query).get("__biz")
            if biz:
                return biz[0] == data["biz"]
    return False


def import_target(data):
    dest = local("profile")
    if dest.resolve() != ROOT/"private"/"target.json" or dest.exists() or (Path.home()/".gs_s"/"target.json").exists():
        raise ValueError("已有本机配置或路径异常，未覆盖。")
    if not matches(data, local("database")):
        raise ValueError("配置不完整或与当前文章库不符，请选择原设备的 target.json。")
    keep = {k:data[k] for k in ("name","gh","biz","aliases") if k in data}
    dest.parent.mkdir(exist_ok=True)
    tmp = dest.with_name(uuid4().hex+".tmp")
    try:
        tmp.write_text(json.dumps(keep,ensure_ascii=False),encoding="utf8")
        os.link(tmp,dest)  # atomic create, never replace
    finally:
        tmp.unlink(missing_ok=True)


def counts(path):
    with closing(readonly(path)) as db:
        return db.execute("SELECT count(*),sum(comment_count),sum(image_count),max(day) FROM posts").fetchone()


def backup(path, folder):
    months = path.parent / "图片库"
    with closing(readonly(path)) as db:
        refs = {r[0] for r in db.execute("SELECT DISTINCT media_zip FROM posts WHERE typeof(media_zip)='text' AND media_zip<>''")}
    files = [path, *sorted(months.glob("*.sqlite3"))]
    if not refs.issubset({p.stem for p in files[1:]}):
        raise ValueError("图片月库不完整，请先恢复缺失文件。")
    folder.mkdir(parents=True, exist_ok=False)
    for src in files:
        dst = folder / src.relative_to(path.parent)
        dst.parent.mkdir(exist_ok=True)
        with closing(readonly(src)) as origin, closing(sqlite3.connect(dst)) as copy:
            origin.backup(copy)
            if copy.execute("PRAGMA quick_check").fetchone()[0] != "ok":
                raise ValueError("备份完整性检查失败。")


def update(row, progress):
    path = local("database")
    reader = local("reader")
    if not path.is_file() or not reader.is_file():
        return "缺少文件", "请恢复原始数据库和展示/打开阅读.exe。没有创建空库。"
    try:
        configured = matches(target(),path)
    except (OSError,ValueError,AttributeError):
        configured = False
    if not configured:
        return "待配置", "请在首页导入原设备的 target.json。采集未启动，数据库未修改。"
    before = counts(path)
    folder = STATE / "backups" / (row["started"][:19].replace(":","-")+"_"+row["id"][:8])
    progress("备份中", "正在备份主库和图片月库，请保持公众号列表打开。")
    try:
        backup(path, folder)
    except (ValueError, sqlite3.Error, OSError):
        return "备份失败", "请检查主库、图片月库和磁盘空间。未启动写入。"
    progress("采集中", "请在微信阅读器第一个标签打开目标公众号列表，保持微信在前台。按住 Esc 可停止。")
    env = dict(os.environ, PYTHONUTF8="1", PYTHONIOENCODING="utf-8")
    with subprocess.Popen([str(reader),"--update"], cwd=ROOT, env=env, stdin=subprocess.DEVNULL,
                          stdout=subprocess.PIPE, stderr=subprocess.STDOUT, creationflags=HIDDEN) as proc:
        progress("采集中","正在定位微信阅读器和公众号列表。",proc.pid)
        for raw in proc.stdout:
            line = raw.decode("utf8","replace")
            if "前台" in line:
                progress("采集中","请切回微信阅读器，保持公众号列表在前台。按住 Esc 可停止。")
            elif "已入库" in line:
                progress("采集中","正在保存文章、配图和留言，完成后逐项校验。")
        code = proc.wait()
    progress("校验中","正在检查数据库、留言引用和图片完整性。")
    checked = subprocess.run([str(reader),"--check"], cwd=ROOT, env=env, capture_output=True,
                             timeout=300, creationflags=HIDDEN)
    label = "备份位于 private/workbench/backups/"+folder.name
    if checked.returncode:
        return "校验失败", "请暂停后续操作，保留原库与备份待查。"+label
    after = counts(path)
    report = (f"新增文章 {after[0]-before[0]} 篇，留言及回复 {after[1]-before[1]} 条，图片 {after[2]-before[2]} 张。"
              f"最新文章日期 {after[3]}。数据库校验通过。{label}")
    if code == 2:
        return "部分完成", "部分文章需重试。"+report
    if code:
        return "采集中断", "请核对微信登录和首个标签中的目标公众号列表，保持窗口在前台后重试。"+report
    if before == after:
        return "无新增", report+" 本次未写入新内容，不能据此断定微信没有新回复。"
    return "已入库", report+" 请手动点击第 2 步比对。"
