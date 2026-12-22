"""只在临时目录模拟换机和两日更新，不写正式档案。"""
from pathlib import Path
from tempfile import TemporaryDirectory
from datetime import datetime
from contextlib import redirect_stdout,closing
import io,shutil,importlib.util,sqlite3
from html.parser import HTMLParser

def rejects(fn):
    try:fn()
    except ValueError:return
    raise AssertionError("意外接受无效输入")

def run(root):
    src=Path(__file__).resolve().parent
    dst=root/'知识节点'
    dst.mkdir()
    (root/'源码/src').mkdir(parents=True)
    for f in ['config.json','源码/src/project_settings.py']:shutil.copyfile(src.parent/f,root/f)
    (dst/'草稿').mkdir()
    for name in ('节点.py','初始规则.json','黑箱.py','黑箱认识论.md'):
        shutil.copyfile(src/name,dst/name)
    (dst/'03_核验').mkdir()
    for f in (src/'03_核验').glob('00001_*.json'):shutil.copyfile(f,dst/'03_核验'/f.name)
    (dst/'02_预测').mkdir()
    (root/'数据库').mkdir()
    with closing(sqlite3.connect(root/'数据库/GS_S.sqlite3')) as c, c:
        c.executescript("""create table posts(id,day,clock,title,body,url,captured,state,comment_count,image_count);
        create table comments(post_id,seq,parent_seq,author,shown,text,images);""")
    spec=importlib.util.spec_from_file_location('demo',dst/'节点.py')
    m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)
    from project_settings import pdf_folder,report_pdf,local
    first=m.load()['events'][0]
    original=m.method.original(first)
    assert not original.exists()
    m.main(['自检'])
    original.parent.mkdir(parents=True,exist_ok=True)
    original.write_bytes(b'changed')
    rejects(lambda:m.main(['自检']))
    shutil.copyfile(src.parent/original.relative_to(root),original)
    m.main(['自检'])
    for srcname,kind in [('02_预测/20261223_盘前深度推演.md','盘前'),('02_预测/20261223_早盘独立推演.md','早盘'),
                         ('02_预测/20261223_收盘初判.md','收盘'),('03_核验/20261223_逐句精读与盘前补充.md','核验'),
                         ('03_核验/午后/2026-12-23.md','核验'),('01_理解/20261223_专题.md','专题')]:
        assert report_pdf(dst/srcname).parent==pdf_folder(kind)
    rejects(lambda:report_pdf(dst/'02_预测'/'GS_S_20261221.md'))
    def clock(d,h):m.now=lambda:datetime.fromisoformat(d+'T'+h+':00+08:00')
    def commit(x):
        path=dst/'草稿'/'test.json'
        path.write_text(m.dump(x),encoding='utf8')
        m.main(['提交',str(path)])
    def fill(x):
        if isinstance(x,dict):return {k:fill(v) for k,v in x.items()}
        if isinstance(x,list):return [fill(v) for v in x]
        return x or '模拟数据'
    def weigh(x,base):
        z=x['时效对照']
        z.update(基准交易日=base,甲='卖回新增仓位',乙='全留',取舍与反证='若同伴与持仓一起修复则全留')
        for row,vote in zip(z['分层'].values(),['甲','甲','缺证','乙']):
            row.update(倾向=vote,理由='模拟证据或资料缺口')
        assert m.method.score(z)=={'甲':75,'乙':10,'中性':0,'缺证':15}
        return z
    for i,d in enumerate(('2026-12-22','2026-12-23')):
        prev='2026-12-21' if i==0 else '2026-12-22'
        clock(prev,'15:35')
        first=fill(m.template('初判',d,m.load()))
        first.update(资料截止=prev+' 15:20',首选动作='持有不动',买入单选='模拟数据' if i else '对照股',买入把握百分数='60')
        z=weigh(first,prev)
        if not i:
            old={k:v for k,v in first.items() if k!='时效对照'}
            rejects(lambda:commit(old))
            m.validate(old,m.load(),m.now(),archived=True)
            rejects(lambda:commit(dict(first,时效对照=dict(z,基准交易日=d))))
            rejects(lambda:commit(dict(first,时效对照=dict(z,乙=z['甲']))))
            rejects(lambda:m.method.score(dict(z,分层={})))
            rejects(lambda:m.method.score(dict(z,版本='未知')))
            row=z['分层']['近1至3日']
            row['倾向']='未知'
            rejects(lambda:commit(first))
            row['倾向']='中性'
            assert m.method.score(z)=={'甲':25,'乙':10,'中性':50,'缺证':15}
            row['倾向']='甲'
        commit(first);rejects(lambda:commit(first))
        m.main(['草稿','预测',d])
        x=fill(m.read(dst/'草稿'/f'{d}_预测.json'))
        x.update(资料截止=d+' 08:00',首选动作='加仓',买入把握百分数='80',旧仓对照=[dict(标的='模拟股',旧判断='不加',新判断='加',依据='模拟')])
        weigh(x,prev)
        clock(d,'08:45')
        rejects(lambda:commit(dict(x,时效对照=dict(x['时效对照'],基准交易日=d))))
        unfinished=dict(x['时效对照'],取舍与反证='')
        assert m.method.score(unfinished)['甲']==75
        rejects(lambda:commit(dict(x,时效对照=unfinished)))
        clock(d,'09:15');rejects(lambda:commit(x))
        clock(d,'08:50');commit(x);rejects(lambda:commit(x))
        clock(d,'11:00')
        r=fill(m.template('核验',d,m.load()))
        assert '时效复核' in r
        rejects(lambda:commit(dict(r,时效复核='')))
        commit(r)
        assert '暂无可判定样本' in next(v for v in m.stats(m.load()) if v.startswith('首选动作')) if not i else '1/1' in next(v for v in m.stats(m.load()) if v.startswith('首选动作'))
        r.update(类型='补证',初判买入核验='落空',买入核验='落空' if i else '命中',变更理由='模拟后帖',首选核验='落空' if i else '命中',加仓核验='否' if i else '是',时段核验='未知' if i else '命中',手法核验='未知' if i else '落空')
        if i:
            rejects(lambda:commit(dict(r,初判买入核验='命中')))
        commit(r)
    fix=fill(m.template('修正',d,m.load(),'R10'))
    rejects(lambda:commit(fix))
    fix['新版规则']['状态']='降权';commit(fix)
    assert m.load()['rules']['R10']['状态']=='降权'
    a=m.stats(m.load())
    z=' '.join(a)
    assert all(m in z for m in ['1/2','时段 1/1','手法 0/1','新判断抓到 1、误报 1','平均平方误差 0.340','盘前改对 1 天','收盘初判 2 份'])
    assert len(list(dst.glob('0[234]_*/*.html')))==10
    assert len(list((dst/'02_预测').glob('*.json')))==4
    assert len(list((dst/'03_核验').glob('*.json')))==5
    assert len(list((dst/'04_进化').glob('*.json')))==1
    assert m.method.version(m.load()) in (dst/'总大脑.md').read_text('utf8')
    brain=(dst/'总大脑.md').read_text('utf8')
    concepts=brain.split('## 可迁移的判断')[1].split('## 最后一次披露')[0]
    examples=brain.split('## 案例、反例与检验方法')[1].split('## 逐日档案')[0]
    out=io.StringIO()
    with redirect_stdout(out):m.main(['原则'])
    for rule in m.load()['rules'].values():
        assert rule['判断'] in concepts and rule['判断'] in out.getvalue()
        assert rule['依据'] in examples and rule['反例'] in examples
    assert m.method.weight_note() in brain and m.method.weight_note() in out.getvalue()
    recorded=sorted((dst/'02_预测').glob('*_预测.json'))[-1]
    with redirect_stdout(out):m.main(['计权',str(recorded)])
    assert '甲75分，乙10分，中性0分，缺证15分' in out.getvalue()
    assert any('近1至3日 · 50%' in f.read_text('utf8') for f in (dst/'02_预测').glob('*.html'))
    assert '**依据**' not in concepts and '**反例**' not in concepts
    probe=dict(rule,依据='案例代号甲',反例='案例代号乙')
    assert m.principle(probe)==m.principle(rule)
    assert '模拟数据' in (dst/'每日档案.html').read_text('utf8')
    assert '开盘附近' in (dst/'黑箱认识论.html').read_text('utf8')
    # The daily list must also show PDFs that have no matching ledger entry yet.
    noon=report_pdf(dst/'02_预测'/'午后'/'2026-12-24.md')
    assert noon==pdf_folder('午后')/'20261224_午后推演.pdf'
    noon.parent.mkdir(parents=True,exist_ok=True)
    noon.touch()
    report_pdf(dst/'02_预测'/'20261223_盘前深度推演.md').touch()
    h=dst/'打开知识节点.html'
    first=h.read_bytes();m.main(['重建']);assert first==h.read_bytes()
    index=(dst/'每日档案.html').read_text('utf8')
    assert 'PDF · 盘前深度推演' in index and 'PDF · 午后推演' in index
    assert '2026-12-24' in index
    assert not list(dst.rglob('*.pdf'))
    from urllib.parse import unquote
    import re
    for page in (dst/'每日档案.html',local('pdf_dir')/'报告目录.html'):
        links=re.findall(r'href="([^"]+\.pdf)"',page.read_text('utf8'))
        assert len(links)==3 and all((page.parent/unquote(link)).is_file() for link in links)
    HTMLParser().feed(h.read_text(encoding='utf8'))
    with closing(sqlite3.connect(root/'数据库/GS_S.sqlite3')) as c, c:
        c.execute("insert into posts(day) values (?)",(d,))
    assert d in m.changes(m.load())
    last=sorted((dst/'04_进化').glob('*.json'))[-1]
    last.write_text(last.read_text(encoding='utf8').replace('降权','停用'),encoding='utf8')
    rejects(m.load)

if __name__=='__main__':
    with TemporaryDirectory() as tmp,redirect_stdout(io.StringIO()):
        run(Path(tmp).resolve())
    print('通过：报告分目录、缺少阅读版时读取知识、原件校验、分层计权、旧版兼容、时效复核、两版封存、同一事件一致性、概率误差、隔夜改判、异地恢复、截止时间、重复提交、未知与补证、分项计分、新旧对照、规则变更、重建、源库变动、历史改写检测。')
