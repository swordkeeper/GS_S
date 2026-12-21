"""All user-defined paths are relative to the directory containing config.json."""
import json
import os
from pathlib import Path
import re
import shutil
import sys

def load_base():
    start=Path(sys.executable if getattr(sys,'frozen',False) else __file__).resolve().parent
    for folder in (start,*start.parents):
        if (folder/'config.json').is_file() and (folder==start or (start==folder/"展示" and getattr(sys,"frozen",False)) or not getattr(sys,'frozen',False) and (folder/'源码'/'src').resolve()==start):
            return folder
    return start

ROOT=load_base()
CFG=ROOT/'config.json'
DEFAULT={'database':'GS_S.sqlite3','reader_port':18763,'profile':'private/target.json'}
def config():
    data=dict(DEFAULT)
    if CFG.is_file():data.update(json.loads(CFG.read_text('utf-8-sig')))
    return data
def local(key):
    raw=config()[key]
    path=Path(raw)
    if not raw or path.anchor or '..' in path.parts:
        raise ValueError('请在 config.json 中使用项目内相对路径：'+key)
    return ROOT/path
def browser():
    if config().get('browser'):return str(local('browser'))
    for exe in ('chrome','msedge','chromium','google-chrome'):
        found=shutil.which(exe)
        if found:return found
    for key in ('PROGRAMFILES','PROGRAMFILES(X86)','LOCALAPPDATA'):
        if not os.environ.get(key):continue
        for name in ('Google/Chrome/Application/chrome.exe','Microsoft/Edge/Application/msedge.exe'):
            p=Path(os.environ[key])/name
            if p.is_file():return str(p)
    return None
def font():
    if config().get('font'):return str(local('font'))
    return 'arial.ttf'
def target():
    path=local('profile')
    if not path.is_file():
        path=Path.home()/'.gs_s'/'target.json'
    if not path.is_file():raise ValueError('请先按说明填写本机专用的采集配置。')
    data=json.loads(path.read_text('utf-8-sig'))
    if not all(isinstance(data.get(k),str) and data[k].strip() for k in ('name','biz','gh')):
        raise ValueError('缺少公众号名称、业务标识或原始编号。')
    return data

def display(text,profile):
    if not isinstance(text,str):return text
    for x in sorted([profile['name'],*profile.get('aliases',[])],key=len,reverse=True):
        if x:text=re.sub(re.escape(x),'GS_S',text,flags=re.I)
    return text
