"""只读取项目、本机配置和任务元数据。由 Codex 按接续协议执行修复。"""
import hashlib,json,os,subprocess,sys,tomllib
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
def plan(folder,thread):
    spec=json.loads((local('schedule')).read_text('utf-8-sig'))
    if spec['timezone']!='Asia/Shanghai':raise ValueError('请核对时区')
    jobs=[]
    for p in folder.glob('*/automation.toml'):
        job=tomllib.loads(p.read_text('utf-8-sig'))
        if job.get('kind')=='heartbeat':jobs.append(job)
    for item in spec['tasks']:
        key=item['key']
        tag='[GS_S/'+key+']'
        version=hashlib.sha256(json.dumps(item,sort_keys=True,ensure_ascii=False).encode()).hexdigest()[:12]
        delivery=('盘前第一页面向读者按重要性排序隔夜消息并说明影响，结合年内手法变化和最近实盘给出选股与可推翻分支。' if key=='morning' else '')+'有正式研究时交付完整中文 PDF 和链接。'
        prompt=f'{tag} 定义 {version}。先按项目 AGENTS.md 同步 Git，再读取管理/定时任务.json 中 key 为 {key} 的最新任务，按知识节点/每日操作.md 的固定报告标准执行。{delivery}后台不触发换机接管。清单缺失、错时或分叉时不重复执行。同日同任务已有正式结论时不得重写，只核对缺失的交付件及新增证据。'
        found=[j for j in jobs if tag in j['prompt'] or j['name'] in [item['name'],*item.get('aliases',[])]]
        found.sort(key=lambda j:(j.get('target_thread_id')!=thread,j['status']!='ACTIVE',j['id']))
        fields=dict(name=item['name'],rrule=item['rrule'],prompt=prompt,status='ACTIVE',target_thread_id=thread)
        op='create' if not found else ('keep' if all(found[0].get(k)==v for k,v in fields.items()) else 'update')
        yield dict(operation=op,id=found[0]['id'] if found else None,**fields,duplicates=[j['id'] for j in found[1:] if j['status']=='ACTIVE'])
if __name__=='__main__':
    if len(sys.argv)==2:
        directory=Path(os.environ.get('CODEX_HOME') or Path.home()/'.codex')/'automations'
        print(json.dumps(list(plan(directory,sys.argv[1])),ensure_ascii=False,indent=2))
    else:status()
