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
def pdf_dir():
    """Reader deliverables never share a directory with the research ledger."""
    out=local('pdf_dir').resolve()
    brain=local('knowledge').resolve()
    if ROOT not in out.parents or out==brain or brain in out.parents or out in brain.parents:
        raise ValueError('pdf_dir 应位于项目内，并与知识目录分开')
    return out

def pdf_folder(kind):
    name=config()['pdf_folders'][kind]
    out=pdf_dir()
    path=(out/name).resolve()
    if Path(name).name!=name or path.parent!=out:
        raise ValueError('pdf_folders 只能填写输出目录下的分类名')
    return path

def report_pdf(src):
    """Route the PDF by research purpose without moving or modifying its source."""
    src=Path(src).resolve()
    title=src.stem
    if local('reviews').resolve() in src.parents or any(s in title for s in ('核验','复盘','补证')):
        kind='核验'
    elif '午后' in src.relative_to(ROOT).parts or '午后' in title or '午间' in title:
        kind='午后'
    elif '收盘' in title or '初判' in title:
        kind='收盘'
    elif any(s in title for s in ('早盘','盘中','开盘')):
        kind='早盘'
    elif '盘前' in title or '隔夜' in title or local('predictions').resolve() in src.parents:
        kind='盘前'
    else:
        kind='专题'
    if kind=='午后' and re.fullmatch(r'\d{4}-\d{2}-\d{2}',title):
        title=title.replace('-','')+'_午后推演'
    if title.casefold()=='gs_s_20261221':
        raise ValueError('原始封存报告不可覆盖，另用带日期的文件名')
    return pdf_folder(kind)/(title+'.pdf')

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
