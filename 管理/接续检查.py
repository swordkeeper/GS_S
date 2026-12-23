"""只读取项目、本机配置。由 Codex 按接续协议执行修复。"""
import subprocess,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'源码'/'src'))
from project_settings import target,local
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
    try:target();print('采集配置已找到')
    except (OSError,ValueError):print('采集配置缺失或无效')
if __name__=="__main__":
    status()
