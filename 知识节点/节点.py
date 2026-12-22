"""GS_S 离线知识节点。只读源库，追加研究事件，生成可移植摘要。Python 3.10+。"""
from pathlib import Path
import 黑箱 as method
from contextlib import closing
from datetime import date, datetime, timedelta, timezone
import sys, sqlite3, json, hashlib, html, os, re

D=Path(__file__).resolve().parent
ROOT=D.parent
sys.path.insert(0,str(ROOT/'源码'/'src'))
from project_settings import local

BASE=D/'初始规则.json'
ORDERS=('初判','预测','核验','补证','修正')
TZ=timezone(timedelta(hours=8))
def now(): return datetime.now(TZ)
def require(ok,msg):
    if not ok: raise ValueError(msg)
def dump(o): return json.dumps(o,ensure_ascii=False,indent=2)+'\n'
def digest(b): return hashlib.sha256(b).hexdigest()
def read(p): return json.loads(p.read_text(encoding='utf-8-sig'))
def encode(o): return json.dumps(o,ensure_ascii=False,sort_keys=True,separators=(',',':')).encode()
def day(s):
    require(date.fromisoformat(s).isoformat()==s,'日期格式 YYYY-MM-DD')
    return s
def db():
    require(local("database").is_file(),"本机没有文章库，查帖前请单独恢复数据库。")
    c=sqlite3.connect((local('database')).as_uri()+'?mode=ro',uri=True)
    c.row_factory=sqlite3.Row
    return c
def posts(c,d):
    return [dict(r) for r in c.execute('select id,day,clock,title,body,url,captured,state,comment_count,image_count from posts where day=? order by clock,id',(day(d),))]
def comments(c,p):
    return [dict(r) for r in c.execute('select seq,parent_seq,author,shown,text,images from comments where post_id=? order by seq',(p['id'],))]
def fingerprint(c,d):
    a=posts(c,d)
    if not a: return '无帖'
    return digest(encode([[p,comments(c,p)] for p in a]))
def lookup(d):
    with closing(db()) as c:
        a=posts(c,d)
        require(a,'此日未入库')
        for p in a:
            print(p['day'],p['clock'],p['title'],p['url'],p['state'])
            for x in json.loads(p['body']): print(x.get('text') or str(x.get('image')))
            for r in comments(c,p):
                print('#'+str(r['seq']),'作者' if r['author'] else '读者',r['shown'],r['text'])
def new_state():
    rules={r['编号']:r for r in read(BASE)}
    return dict(rules=rules,firsts={},edits=[],meta=[],versions={},events=[],plans={},reviews={},scans={},current=None,head=digest(encode(list(rules.values()))))
def template(t,d,s,code=None):
    x={'类型':t,'日期':day(d)}
    if t in ('初判','预测'):
        x.update(dict(资料截止='',仓位依据='',首选动作='',首选标的='',预计时段='',手法='',把握与理由='',新仓首选='',竞争者及放弃原因='',条件预案=[dict(最早可知='',如果='',那么='',取消条件='') for _ in range(2)],旧仓对照=[],依据及规则=''))
    elif t in ('核验','补证'):
        x.update(dict(信息截止='',证据='',操作='',时间与手法='',盘面='',分支核对='',首选核验='未知',时段核验='未知',手法核验='未知',加仓核验='不适用',偏差='',仓位快照='',待查=''))
        plan=s['plans'].get(d)
        if (plan and plan['旧仓对照']) or (s['events'] and d==s['events'][0]['日期']): x['加仓核验']='未知'
        if t=='补证':x['变更理由']=''
    elif t=='修正':
        require(code,'指定规则编号，如 R10')
        base=s['rules'].get(code)
        x.update(dict(理由='',对应记录='',新版规则=base or dict.fromkeys(next(iter(s['rules'].values())),'')))
        x['新版规则']=dict(x['新版规则'],编号=code)
    else: raise ValueError('可选 '+str(ORDERS))
    return method.extend(x,s)

def filled(x):
    if isinstance(x,str):return bool(x.strip())
    if isinstance(x,dict):return all(filled(v) for v in x.values())
    if isinstance(x,list):return all(filled(v) for v in x)
    return False
def validate(x,s,stamp,*,archived=False):
    d=day(x['日期']); t=x['类型']
    require(filled(x),'有空白字段。不能确认的事实明确写未知。')
    if t=='起点':
        require(not s['events'] and d=='2026-12-21','起点只允许一次')
        # The historical receipt stays immutable. Verify its PDF separately during 自检.
        return
    require(s['events'] and t in ORDERS,'非法记录类型')
    code=x.get('新版规则',{}).get('编号')
    expected=template(t,d,s,code)
    if archived and '时效对照' not in x:
        expected.pop('时效对照',None)  # 只兼容启用分层前已经封存的预测
    require(set(x)==set(expected),'字段不匹配，请用草稿生成')
    if '时效对照' in expected:
        z=x['时效对照']
        method.score(z)
        require(archived or z['版本']==method.PROFILE,'新预测请用当前权重版本')
        base_day=day(z['基准交易日'])
        require(base_day<=x['资料截止'][:10] and base_day<d,'收盘和盘前以目标日前已收盘的最近交易日为准，不能晚于资料截止')
    if '时效复核' in expected:
        require(isinstance(x['时效复核'],str) and x['时效复核'].strip(),'写清权重影响或核验缺口')
    method.check(x,s,stamp,require)
    if t in ('初判','预测'):
        require(d not in s['plans'] and d not in s['reviews'],'已有预测或已知结果，不能重写')
        require(d>max(s['reviews']) and stamp.strftime('%Y-%m-%d %H:%M')<d+' 09:15','只接受目标交易日北京时间 09:15 之前的前瞻预测')
        cut=datetime.strptime(x['资料截止'],'%Y-%m-%d %H:%M').replace(tzinfo=TZ)
        require(cut<=stamp,'资料截止不能晚于提交时间')
        require(x['首选动作'] in ('新开','加仓','减仓','清仓','持有不动','空仓','排单','撤单','做T','不新开'),'首选动作不在词表内')
        require(isinstance(x['条件预案'],list) and x['条件预案'] and all(set(z)=={'最早可知','如果','那么','取消条件'} for z in x['条件预案']),'至少一个完整分支')
        a=x['旧仓对照']
        require(isinstance(a,list) and len(a)<=1,'每天固定一只对照旧仓，或空列表')
        if a:
            z=a[0]
            require(set(z)=={'标的','旧判断','新判断','依据'} and {z['旧判断'],z['新判断']}<={'加','不加'},'旧仓对照用 加 或 不加')
    elif t in ('核验','补证'):
        if t=='补证' and d in s['reviews']:
            for k in ('首选核验','加仓核验'):
                require(not (s['reviews'][d][k] in ('命中','落空','是','否') and x[k]=='未知') or '撤回' in x['变更理由'],'已判定项变未知请写明撤回依据')
        require((d in s['reviews'])==(t=='补证'),'首次用核验，已有核验用补证')
        require(d<=stamp.date().isoformat(),'尚未到核验日期')
        require(x['首选核验'] in ('命中','落空','未知','无预测'),'核验状态错误')
        require((x['首选核验']=='无预测')==(d not in s['plans'] and d!=s['events'][0]['日期']),'无预测不得评分，已有预测不得标无预测')
        for k in ('时段核验','手法核验'):
            require(x[k] in ('命中','落空','未知','不适用'),'时段与手法核验须填命中、落空、未知或不适用')
            if x['首选核验']!='命中':require(x[k] in ('未知','不适用'),'只有首选动作与标的命中，才能另评手法与时段')
        require(x['加仓核验'] in ('是','否','未知','不适用'),'加仓核验错误')
        require((x['加仓核验']=='不适用')==(template(t,d,s)['加仓核验']=='不适用'),'是否有旧仓对照不一致')
    elif t=='修正':
        r=x['新版规则']
        require(re.fullmatch(r'R\d{2,}',code) and set(r)==set(next(iter(s['rules'].values()))),'新版规则字段不全')
        require(s['rules'].get(code)!=r,'规则没有变化')
        require(r['状态'] in ('待验证','跨月观察','样本倾向','作者表述','降权','停用'),'无效规则状态')
        require(any(d==a['日期'] for a in s['events'] if a['类型'] in ('核验','补证','起点')),'先提交对应日期核验或补证')
def apply(s,envelope):
    x=envelope['内容']; d=x['日期'];t=x['类型']
    require(envelope['前序']==s['head'],'前序不匹配，检查是否缺少记录或改写过历史')
    check=digest(encode({k:v for k,v in envelope.items() if k!='摘要'}))
    require(check==envelope['摘要'],'历史内容发生变化')
    validate(x,s,datetime.fromisoformat(envelope['北京时间']).astimezone(TZ),archived=True)
    s['events'].append(x);s['head']=check
    if t=='预测':s['plans'][d]=x
    if t=='修正':s['rules'][x['新版规则']['编号']]=x['新版规则']
    method.register(x,s,envelope,require)
    if t in ('起点','核验','补证'):
        s['reviews'][d]=x;s['scans'][d]=envelope['当日库快照']
        s['current']=s['reviews'][max(s['reviews'])]
def load():
    s=new_state()
    files=[p for folder in {method.archive(t) for t in ORDERS} for p in folder.glob('*.json')]
    for i,p in enumerate(sorted(files,key=lambda p:p.name),1):
        require(p.parent==method.archive(read(p)['内容']['类型']),'记录分类错误：'+p.name)
        require(p.name.startswith(f'{i:05d}_'),'记录编号不连续')
        apply(s,read(p))
    require(s['events'],'缺少初始化记录')
    return s
def append(s,x):
    stamp=now();d=x['日期'];t=x['类型']
    validate(x,s,stamp)
    if local('database').is_file():
        with closing(db()) as c:
            if t in ('初判','预测'):require(not posts(c,d),'目标日已有文章，不能补写事前判断')
            h=fingerprint(c,d)
    else:
        h='本机无源库，未比对'
        print(h+'。请确认资料来源与时点，不能将缺库视为无帖。')
    e={'前序':s['head'],'北京时间':stamp.isoformat(timespec='seconds'),'当日库快照':h,'内容':x}
    projected=dict(s,edits=list(s['edits']),rules=dict(s['rules']))
    if t=='修正':
        projected['edits'].append((d,x['新版规则']['编号']))
        projected['rules'][x['新版规则']['编号']]=x['新版规则']
    e['规则版本']=method.version(projected)
    e['摘要']=digest(encode(e))
    apply(s,e)
    i=len(s['events'])
    folder=method.archive(t)
    folder.mkdir(parents=True,exist_ok=True)
    path=folder/f'{i:05d}_{d}_{t}.json'
    with path.open('x',encoding='utf8',newline='\n') as f:f.write(dump(e))
    print('已追加',path.name)
def stats(s):
    results=[s['reviews'].get(d,{}).get('首选核验','待核') for d in s['plans']]
    hit=results.count('命中');miss=results.count('落空')
    a=[(d,p['旧仓对照'][0]) for d,p in sorted(s['plans'].items()) if p['旧仓对照']]
    count=[0]*5
    for d,z in a[:10]:
        v=s['reviews'].get(d,{}).get('加仓核验')
        if v not in ('是','否'):continue
        count[0]+=1
        for i,k in enumerate(('旧判断','新判断')):
            if z[k]=='加':count[1+i*2+(v=='否')]+=1
    def subscore(k):
        z=[s['reviews'][d][k] for d in s['plans'] if d in s['reviews'] and s['reviews'][d]['首选核验']=='命中']
        n=z.count('命中')+z.count('落空')
        return f"{z.count('命中')}/{n}" if n else '暂无可判定样本'
    score=f'{hit}/{hit+miss}' if hit+miss else '暂无可判定样本'
    return method.summary(s)+[f'首选动作与标的同时猜中：{score}。落空 {miss}，未知 {results.count("未知")}，待核 {results.count("待核")}。未计入 12/21 回顾。',
            f'首选命中后另评：时段 {subscore("时段核验")}，手法 {subscore("手法核验")}。分母只含对应维度有证据的样本。',
            f'旧仓加仓对照：首轮登记 {min(10,len(a))}/10，已判定 {count[0]}。旧判断抓到 {count[1]}、误报 {count[2]}；新判断抓到 {count[3]}、误报 {count[4]}。未确认的不当作没有加仓。',
            '已登记待核：'+('、'.join(sorted(set(s['plans'])-set(s['reviews']))) or '无')]
def changes(s):
    with closing(db()) as c:
        a=[r[0] for r in c.execute('select distinct day from posts where day>=? order by day',(s['events'][0]['日期'],))]
        return [d for d in sorted(set(a)|set(s['scans'])) if s['scans'].get(d)!=fingerprint(c,d)]

def show(v):
    if isinstance(v,list):return ' / '.join(map(show,v)) or '无'
    if isinstance(v,dict):return ' · '.join(k+'＝'+show(w) for k,w in v.items())
    return str(v)
def replace(path,buf):
    if path.is_file() and path.read_text(encoding='utf8')==buf:return
    tmp=path.with_suffix(path.suffix+'.tmp')
    tmp.write_text(buf,encoding='utf8')
    os.replace(tmp,path)
TRANSFER='先把股票换成它当时的角色，写出条件、可能动作和失效信号。换一批股票再问一次，若判断仍靠原来的名字才成立，就留在案例里。'
def principle(r):
    label=' · '.join(r[k] for k in ('编号','维度','状态'))
    return label,r['标题'],r['判断']

def render(s):
    esc=html.escape
    c=s['current']; ev=s['events'];rules=s['rules']
    title='GS_S · 总大脑 · '+method.version(s)
    sub=f'GS_S　/　最近核验 {c["日期"]}　/　{len(rules)} 条判断　/　{len(ev)} 条记录'
    md=['# '+title,sub,'按最后披露保留仓位。先查补证，再做新推演。先读同目录 黑箱认识论.md 与 每日操作.md，旧版基础说明见 README.md。']
    page=['''<!doctype html><html lang="zh-CN"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>GS_S｜知识节点</title><style>
*{box-sizing:border-box}body{margin:0;background:#f3f4ef;color:#17333a;font:17px/1.85 system-ui,"Microsoft YaHei",sans-serif}
main{margin:auto;max-width:970px;padding:22px}header{background:#11383c;color:white;padding:28px;border-radius:18px}
header small{color:#afe0ce}h1{font-size:clamp(25px,4vw,36px);margin:6px 0}h2{margin:34px 0 10px;font-size:22px}
article,details{background:white;margin:10px 0;border:1px solid #dae4de;border-radius:12px;padding:16px 20px}
summary{cursor:pointer;font-weight:bold}small,b{font-size:14px;color:#087161;margin-right:10px}a{color:#086354}
nav{display:flex;gap:15px;flex-wrap:wrap;margin:16px 0}p{margin:8px 0;overflow-wrap:anywhere}
input{padding:12px;width:100%;border:1px solid #82a79c;background:white;border-radius:8px;font:inherit}
@media(max-width:600px){main{padding:12px}body{font-size:16px}header{padding:18px}summary small{display:block}}
</style><main>''',f'<header><small>{sub}</small><h1>{title}</h1>先还原他当时看得见什么，再看他做了什么。每次修改都留下反例。</header>',
    '<nav><a href="黑箱认识论.html">黑箱认识论 · 图解与练习</a><a href="每日档案.html">每日两版与核验</a><a href="#rules">可迁移的判断</a><a href="#latest">最后披露</a><a href="#score">预测记录</a><a href="#history">逐日档案</a><a href="01_理解/2026/逐句研究/1221/开盘复盘.html">12/21 图文复盘</a>'+method.original_link(D,ev[0])+'<a href="'+method.link_from(D,local('pdf_dir')/'报告目录.html')+'">阅读报告</a><a href="01_理解/2026/逐篇研究.html">全年原文</a></nav>']
    def section(key,name):
        md.append('## '+name);page.append(f'<h2 id="{key}">{name}</h2>')
    def block(kv):
        for k,v in kv.items():
            txt=show(v)
            if k=='时效对照':txt=method.score_text(v)+' '+txt
            md.append(f'**{k}**　{txt}')
            page.append(f'<p><b>{esc(k)}</b>{esc(txt)}</p>')
    section('core','先判断他会怎么做')
    page.append('<article>')
    block({'知识提炼':TRANSFER,'时效权重':method.weight_note(),'目标':'在他披露之前，给出最可能的买卖、持有或不出手，以及改变选择的条件。先看动作和标的，再看时段与理由。股价后来涨跌另算。',
           '判断顺序':'先看市场是否还在惩罚昨天追涨的人，再找出哪个方向带动其他股票。先逐只判断手里的仓位，再看新买候选、买不到时的替代和放弃条件。',
           '证据顺序':'本人原话、配图和当时行情优先。研究者解读用于找盲点，用户观察择要参考。意见相同不增加样本，只有核验后提交的修正才改变规则。'})
    md.append('[研究者解读](05_辅助知识/研究者解读.md) · [用户观察](05_辅助知识/用户观察.md) · [逐日核验](每日档案.html)')
    page.append('<nav><a href="05_辅助知识/研究者解读.md">研究者解读</a><a href="05_辅助知识/用户观察.md">用户观察</a></nav>')
    change=next((x for x in reversed(ev) if x['类型']=='修正'),None)
    if change:
        rule=change['新版规则']
        block({'最近修正':change['日期']+' · '+rule['编号']+' '+rule['标题'],'下一次验证':rule['验证'],'改善证据':change.get('实证进度','待验证')})
    page.append('</article>')
    section('rules','可迁移的判断')
    evidence=['## 案例、反例与检验方法（按规则编号查阅）']
    page.append('<input type="search" id="q" aria-label="筛选判断与案例" placeholder="搜索规则、动作或案例"><div id="cards">')
    for r in rules.values():
        label,heading,idea=principle(r)
        md.extend(['### '+label+'　'+heading,'**判断**　'+idea])
        evidence.append('### '+r['编号']+' · '+r['维度'])
        page.append(f'<article><small>{esc(label)}</small><h3>{esc(heading)}</h3><p>{esc(idea)}</p>'
                    '<details><summary>展开案例、反例与检验方法</summary>')
        for k in ('依据','反例','验证'):
            value=show(r[k])
            evidence.append(f'**{k}**　{value}')
            page.append(f'<p><b>{k}</b>{esc(value)}</p>')
        page.append('</details></article>')
    page.append('</div>')
    section('latest','最后一次披露与待查事项')
    page.append('<article>')
    block({k:c[k] for k in ('信息截止','仓位快照','操作','偏差','待查')})
    unresolved=[d for d,r in sorted(s['reviews'].items()) if any(r.get(k)=='未知' for k in ('首选核验','加仓核验',*method.keys))]
    if unresolved:block({'尚有未知项':'、'.join(unresolved)})
    page.append('</article>')
    section('score','前瞻检验')
    page.append('<article>')
    for line in stats(s):md.append(line);page.append('<p>'+esc(line)+'</p>')
    page.append('</article>')
    for d in sorted(set(s['firsts'])-set(s['plans'])-set(s['reviews'])):
        page.append('<article>');block(s['firsts'][d]);page.append('</article>')
    for d in sorted(set(s['plans'])-set(s['reviews'])):
        page.append('<article>');block(s['plans'][d]);page.append('</article>')
    md.extend(evidence)
    section('history','逐日档案 · 最新在前')
    # Keep the handoff compact. The complete ledger remains in JSON and HTML.
    saved=md.copy()
    for i,x in reversed(list(enumerate(ev,1))):
        label=f'{i:05d} · {x["日期"]} · {x["类型"]}'
        md.append('### '+label)
        page.append('<details'+(' open' if len(ev)==1 else '')+'><summary>'+label+'</summary>')
        block({k:v for k,v in x.items() if k not in ('日期','类型','原件摘要','原件')})
        page.append('</details>')
        if i>=len(ev)-2:saved=md.copy()
    page.append('''<p>完整证据见预测、核验和进化目录与项目数据库。这里只研究公开行为，不提供跟单建议。</p></main>
<script>document.querySelector('#q').oninput=function(){const t=this.value.trim().toLowerCase();document.querySelectorAll('#cards article').forEach(card=>{card.hidden=!card.textContent.toLowerCase().includes(t);card.querySelector('details').open=!!t&&!card.hidden})}</script></html>''')
    method.reports(D,s,replace,show)
    replace(D/'总大脑.md','\n\n'.join(saved)+'\n')
    replace(D/'打开知识节点.html','\n'.join(page))
def main(args):
    cmd=args[0] if args else '状态'
    if cmd=='查帖':lookup(day(args[1]));return
    s=load()
    if cmd=='原则':
        print(TRANSFER)
        print(method.weight_note())
        for r in s['rules'].values():print(*principle(r),sep='　')
        return
    if cmd=='计权':
        z=read(Path(args[1]))
        item=z.get('内容',z)
        require('时效对照' in item,'该记录没有分层证据，旧预测不补算')
        print(method.score_text(item['时效对照']))
        return
    if cmd=='草稿':
        t=args[1]; d=args[2]
        x=template(t,d,s,args[3] if len(args)>3 else None)
        (D/'草稿').mkdir(exist_ok=True)
        path=D/'草稿'/f'{d}_{t}.json'
        if path.exists():
            path=path.with_name(f'{d}_{t}_{now().strftime("%H%M%S%f")}.json')
        with path.open('x',encoding='utf-8') as f:f.write(dump(x))
        if '时效对照' in x or '时效复核' in x:
            print(method.weight_note(),file=sys.stderr)
        if t in ('修正','核验','补证'):
            print(TRANSFER+' 个股和日期放在依据、反例及逐项对照里。',file=sys.stderr)
        print(path);return
    if cmd=='提交':
        path=Path(args[1]).resolve()
        require(path.parent==D/'草稿','仅提交本节点草稿目录下的 JSON')
        lock=D/'.写入中'
        with lock.open('x') as f:
            try:
                s=load();append(s,read(path));render(load())
            finally:
                f.close();lock.unlink()
    elif cmd=='重建':render(s)
    elif cmd not in ('状态','自检'):raise ValueError('状态 / 原则 / 自检 / 计权 文件 / 查帖 日期 / 草稿 类型 日期 [规则编号] / 提交 文件 / 重建')
    if cmd=='自检':
        require(all(r['编号']==k for k,r in s['rules'].items()),'编号不匹配')
        first=s['events'][0]
        original=method.original(first)
        if original.is_file():
            require(digest(original.read_bytes())==first['原件摘要'],'封存 PDF 与原始摘要不符')
        else:print('未找到原始封存 PDF，未核对原件摘要。知识记录仍可读取。')
        if local('database').is_file():
            with closing(db()) as c:
                require(c.execute('pragma quick_check').fetchone()[0]=='ok','源库校验失败')
                print('源库文章',c.execute('select count(*) from posts').fetchone()[0])
        print('知识记录连续。尾部摘要',s['head'])
    print('规则',len(s['rules']),'记录',len(s['events']))
    print(*stats(s),sep='\n')
    if not local('database').is_file():print('知识档案模式：未发现本机文章库，未校验原帖或检查新增。')
    else:print('源库新增或变化（自 12/21 起）',changes(s) or '无；仅限已入库内容，不代表微信没有新回复')
    print('最近核验',s['current']['日期'],s['current']['待查'])
if __name__=='__main__':
    try:main(sys.argv[1:])
    except (ValueError,IndexError,TypeError,KeyError,OSError,sqlite3.Error) as e:
        sys.exit('未完成，请核对参数、记录和路径：'+str(e))
