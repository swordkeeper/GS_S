"""只读取项目文件与原文来源。由 Codex 按接续协议执行修复。"""
import sqlite3,subprocess,sys
from contextlib import closing
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'源码'/'src'))
from project_settings import archive_biz,local
def git(*args):
    return subprocess.check_output(['git',*args],cwd=ROOT).decode().strip()
def status():
    print('提交',git('rev-parse','--short','HEAD'))
    folder=(local('database').parent/'图片库').relative_to(ROOT).as_posix()
    files=set(git('-c','core.quotepath=false','ls-tree','-r','--name-only','HEAD','--',folder).splitlines())
    files.update(p.relative_to(ROOT).as_posix() for p in (ROOT/folder).glob('*.sqlite3'))
    files.update(p.relative_to(ROOT).as_posix() for p in (local('database'),local('reader')))
    for key in sorted(files):
        path=ROOT/key
        if not path.is_file():result='本机缺文件'
        elif path.stat().st_size<256:result='文件异常'
        else:
            head=git('ls-tree','HEAD','--',key)
            result='与 HEAD 一致' if head and head.split()[2]==git('hash-object','--',key) else '有本地变动，请勿覆盖'
        print(key,result)
    try:
        with closing(sqlite3.connect(local('database').resolve().as_uri()+'?mode=ro',uri=True)) as db:
            archive_biz(db)
        print('主库公众号来源唯一，更新时从微信文章列表识别。')
    except (OSError,ValueError,sqlite3.Error):print('无法确定唯一来源，请核对主库和原文链接。')
if __name__=="__main__":
    status()
