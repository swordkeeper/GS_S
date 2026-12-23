"""Local update only. Use the same bundled reader as 展示/一键更新.cmd."""
import re
import os
import sqlite3
import subprocess
import sys
from contextlib import closing
from pathlib import Path

from jobs import ROOT, HIDDEN
sys.path.insert(0, str(ROOT / "源码" / "src"))
from project_settings import local


def readonly(path):
    return sqlite3.connect(path.resolve().as_uri()+"?mode=ro", uri=True, timeout=15)


def counts(path):
    with closing(readonly(path)) as db:
        return db.execute("SELECT count(*),sum(comment_count),sum(image_count),max(day) FROM posts").fetchone()


def update(row, progress):
    path = local("database")
    reader = local("reader")
    if not path.is_file() or not reader.is_file():
        return "缺少文件", "请恢复原始数据库和展示/打开阅读.exe。没有创建空库。"
    before = counts(path)
    label = ""
    hint = "请在微信阅读器打开 GS_S 公众号文章列表，保持可见再重试。"
    progress("识别中", "正在从文章库核对微信阅读器中的公众号列表。")
    env = dict(os.environ, PYTHONUTF8="1", PYTHONIOENCODING="utf-8")
    with subprocess.Popen([str(reader),"--update"], cwd=ROOT, env=env, stdin=subprocess.DEVNULL,
                          stdout=subprocess.PIPE, stderr=subprocess.STDOUT, creationflags=HIDDEN) as proc:
        progress("识别中","正在定位微信阅读器和公众号列表。",proc.pid)
        for raw in proc.stdout:
            line = raw.decode("utf8","replace")
            if "正在备份" in line:
                progress("备份中","列表已定位。正在备份主库和图片月库。")
            elif re.fullmatch(r"备份完成 [0-9T_:-]+",line.strip()):
                label = "备份位于 private/workbench/backups/"+line.strip().split()[-1]
            elif "多个候选" in line:
                hint = "识别到多个候选，请只保留 GS_S 一个公众号列表。"
            elif "与文章库不符" in line:
                hint = "当前公众号与本库不符，请切换到 GS_S 文章列表。"
            elif "向下加载" in line:
                hint = "暂不能匹配列表。请向下加载几篇已入库的旧文后重试。"
            elif "前台" in line:
                progress("采集中","请切回微信阅读器，保持公众号列表在前台。按住 Esc 可停止。")
            elif "已入库" in line:
                progress("采集中","正在保存文章、配图和留言，完成后逐项校验。")
        code = proc.wait()
    if code == 3:
        return "未匹配列表", hint+" 未写入数据库。"
    if code == 4:
        return "备份失败", "请检查主库、图片月库和磁盘空间。未启动写入。"
    progress("校验中","正在检查数据库、留言引用和图片完整性。")
    checked = subprocess.run([str(reader),"--check"], cwd=ROOT, env=env, capture_output=True,
                             timeout=300, creationflags=HIDDEN)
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
    return "已入库", report+" 请手动点击「预测比对与进化」。"
