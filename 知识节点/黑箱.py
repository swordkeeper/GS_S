"""GS_S · 两版封存、同日核验、逐次版本和离线阅读。依赖仅 Python 标准库。"""
import re,html,hashlib,json
from pathlib import Path
from datetime import datetime
from collections import defaultdict

def archive(t):
    from project_settings import local
    group='predictions' if t in ('初判','预测') else 'revisions' if t=='修正' else 'reviews'
    return local(group)

keys=('初判买入核验','买入核验','初判动作核验','新仓核验','卖出核验','看法核验','理由核验')
def version(s):
    data=json.dumps(s['rules'],sort_keys=True,ensure_ascii=False).encode()
    return 'M'+str(1+len(s['edits']))+' · '+hashlib.sha256(data).hexdigest()[:8]

# 证据权重与行为规则版本分开。调整时新增版本，旧档仍用当时的比例。
PROFILES={'W1':{'近1至3日':50,'第4至10日':25,'第11至30日':15,'第31日起':10}}
PROFILE='W1'
def weight_note():
    parts='，'.join(f'{label} {weight}%' for label,weight in PROFILES[PROFILE].items())
    return (f'{PROFILE} 按交易日分配判断依据。{parts}。'
            '先看是否符合他的模式，再用近期本人操作、热点和资金给买卖选择排序。'
            '越远越抽象，第31日起只用可迁移的逻辑，旧票名和旧价位不加分。缺证的分数单列，比例不代表胜率。')

def comparison():
    return {'版本':PROFILE,'基准交易日':'','甲':'','乙':'',
            '分层':{k:{'倾向':'','理由':''} for k in PROFILES[PROFILE]},'取舍与反证':''}

def score(z):
    """只计算已判断的证据分配，不替研究者判读帖子或行情。"""
    def valid(ok,msg):
        if not ok:raise ValueError('时效对照：'+msg)
    valid(isinstance(z,dict) and set(z)==set(comparison()),'请使用草稿中的字段')
    valid(all(isinstance(z[k],str) and z[k].strip() for k in ('版本','基准交易日','甲','乙')),'请填版本、基准日和两个选项')
    valid(isinstance(z['取舍与反证'],str),'取舍与反证须用文字填写')
    valid(z['甲'].strip()!=z['乙'].strip(),'两个选项应有区别')
    weights=PROFILES.get(z['版本'])
    valid(weights and sum(weights.values())==100,'无法识别的权重版本')
    valid(isinstance(z['分层'],dict) and z['分层'].keys()==weights.keys(),'交易日分层不完整')
    totals=dict.fromkeys(('甲','乙','中性','缺证'),0)
    for label,weight in weights.items():
        row=z['分层'][label]
        valid(isinstance(row,dict) and set(row)=={'倾向','理由'},label+'须写倾向和理由')
        vote=row['倾向']
        valid(isinstance(vote,str) and vote in totals,label+'倾向只能是甲、乙、中性或缺证')
        valid(isinstance(row['理由'],str) and row['理由'].strip(),label+'须交代理由或缺口')
        totals[vote]+=weight
    return totals

def score_text(z):
    return z['版本']+'　'+'，'.join(k+str(v)+'分' for k,v in score(z).items())+'。分值仅比较证据，不能当作概率。'

def extend(x,s):
    t=x['类型'];d=x['日期']
    if t in ('初判','预测'):
        x['时效对照']=comparison()
        x.update(盘面判断='',买入单选='',买入把握百分数='',卖出单选='',逐仓计划='',理由预期='',可推翻的证据='',来源与可知时间='')
        if t=='预测':
            x.update(隔夜变化='',与初判差异='')
    elif t in ('核验','补证'):
        if any('时效对照' in s[k].get(d,{}) for k in ('firsts','plans')):
            x['时效复核']=''
        x.update(逐项对照='',判定限制='',最早偏差='',竞争解释='',本次学到='',模型处置='',下次区分条件='')
        x.update({k:('未知' if d in (s['firsts'] if k.startswith('初判') else s['plans']) else '无预测') for k in keys})
    elif t=='修正':
        x.update(旧版不足='',预期改善='',撤回条件='',实证进度='尚未证明提高')
    return x

def check(x,s,stamp,req):
    t=x['类型'];d=x['日期']
    if t in ('初判','预测'):
        if t=='初判':
            req(d not in s['firsts'],'该交易日的收盘初判已封存')
            req(stamp.date().isoformat()<d and stamp.hour>=15,'初判只在目标日前收盘后提交')
            req(x['资料截止']>=stamp.strftime('%Y-%m-%d 15:00'),'收盘初判要使用当日收盘后的资料截止点')
        else:
            req(stamp.date().isoformat()==d,'前一日用初判，预测留给目标交易日 09:15 前')
            if d in s['firsts']:req(x['资料截止']>=s['firsts'][d]['资料截止'],'盘前资料早于初判')
        req(re.fullmatch(r'(?:100|[1-9]?[0-9])',x['买入把握百分数']),'买入把握填 0 到 100 的整数字符串')
        for k in ('买入单选','卖出单选','首选标的','新仓首选'):
            req(not re.search(r'[、,，/；;|或\n]',x[k]),k+'只能选一个对象或无')
        req(len(x['条件预案'])>=2,'预写至少两个能区分的场景')
        req(x['买入单选']!='未知','买入单选须为一个标的或无')
        if x['首选动作'] in ('新开','加仓'):
            req(x['首选标的']==x['买入单选']!='无','主动作是买入时，买入单选应一致')
        if x['首选动作']=='新开':
            req(x['新仓首选']==x['首选标的'],'主动作是新开时，新仓首选应一致')
    if t in ('核验','补证'):
        req(stamp.strftime('%Y-%m-%d %H:%M')>=d+' 09:15','不能在交易日前核验')
        for k in keys:
            yes=d in (s['firsts'] if k.startswith('初判') else s['plans'])
            req(x[k] in (('命中','落空','未知') if yes else ('无预测',)),k+' 不对应已封存版本')
            if t=='补证' and s['reviews'].get(d,{}).get(k) in ('命中','落空') and x[k]=='未知':
                req('撤回' in x['变更理由'],'请在变更理由写明撤回依据')
        if d in s['plans']:
            p=s['plans'][d]
            if p['首选动作'] in ('新开','加仓') and x['首选核验']=='命中':
                req(x['买入核验']=='命中','明确主买入命中，买入单选也应命中')
            if p['首选动作']=='新开':
                req(x['新仓核验']==x['首选核验'],'同一新开事件评分不一致')
        if d in s['plans'] and d in s['firsts']:
            if s['plans'][d]['买入单选']==s['firsts'][d]['买入单选']:
                req(x['买入核验']==x['初判买入核验'],'两版对同一买入事件应给相同结论')
    if t=='修正':
        req(x['实证进度']=='尚未证明提高' or '样本' in x['实证进度'],'请写明对照样本和限制，或保留尚未证明提高')

def register(x,s,e,req):
    d=x['日期'];t=x['类型']
    if t=='初判':s['firsts'][d]=x
    if t=='修正':s['edits'].append((d,x['新版规则']['编号']))
    if t!='起点':req(e.get('规则版本')==version(s),'记录中的规则版本不匹配')
    s['meta'].append((e['北京时间'],version(s)))
    if t=='预测':s['versions'][d]=version(s)

def summary(s):
    results=s['reviews']
    def val(d,k):return results.get(d,{}).get(k,'待核')
    known=('命中','落空')
    def stat(plans,k,err=False):
        ok=no=0
        sq=[]
        for d,p in plans.items():
            v=val(d,k)
            if v not in known:continue
            ok+=v=='命中';no+=v=='落空'
            if err:sq.append((int(p['买入把握百分数'])/100-int(v=='命中'))**2)
        n=ok+no
        return (f'命中 {ok}/{n}，可判 {n}/{len(plans)}' if plans else '尚未登记')+('，平均平方误差 %.3f'%(sum(sq)/n) if sq else '')
    a=s['firsts'];b=s['plans']
    pairs=[d for d in a.keys()&b.keys() if val(d,'初判买入核验') in known and val(d,'买入核验') in known]
    better=sum(val(d,'初判买入核验')=='落空' and val(d,'买入核验')=='命中' for d in pairs)
    worse=sum(val(d,'初判买入核验')=='命中' and val(d,'买入核验')=='落空' for d in pairs)
    lines=[f'规则版本 {version(s)}。收盘初判 {len(a)} 份，盘前定稿 {len(b)} 份。',
           '初判买入单选：'+stat(a,'初判买入核验',True)+'。盘前买入单选：'+stat(b,'买入核验',True)+'。',
           f'两版买入单选均可判 {len(pairs)} 天。盘前改对 {better} 天，改错 {worse} 天。隔夜变化与规则改进分开评价。',
           '盘前选具体股票：'+stat({d:p for d,p in b.items() if p['买入单选']!='无'},'买入核验')+'。盘前猜不买：'+stat({d:p for d,p in b.items() if p['买入单选']=='无'},'买入核验')+'。',
           '　'.join(k[:2]+' '+stat(b,k) for k in ('新仓核验','卖出核验','看法核验','理由核验'))]
    groups=defaultdict(dict)
    for d,p in b.items():groups[s['versions'][d]][d]=p
    for v,g in groups.items():lines.append(v+' 的盘前买入单选：'+stat(g,'买入核验',True)+'。不同日期的成绩不直接证明新版更好。')
    for d in sorted(a.keys()-b.keys()-results.keys()):
        lines.append(d+' 只有收盘初判，尚无盘前定稿。')
    return lines

def markup(title):
    return '''<!doctype html><html lang="zh-CN"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>'''+html.escape(title)+'''</title><style>
*{box-sizing:border-box}body{background:#f3f4ef;color:#153640;margin:0;font:17px/1.88 system-ui,"Microsoft YaHei",sans-serif}
main{max-width:888px;margin:auto;padding:24px}header{border-radius:18px;padding:28px;color:#f3fff9;background:#123b40}
h1{font-size:clamp(24px,4vw,35px);margin:5px 0;line-height:1.5}h2{font-size:24px;line-height:1.55;margin:40px 0 12px}h3{font-size:19px;color:#086355}
a{color:#06675b;text-underline-offset:4px}nav{display:flex;flex-wrap:wrap;gap:18px;margin:16px 0}p{margin:12px 0;overflow-wrap:anywhere;white-space:pre-wrap}
aside,section,article{background:#fff;border:1px solid #dce5df;border-radius:12px;padding:16px 22px;margin:15px 0}aside{background:#e1efe9;border-left:5px solid #08715d}
small{font-size:14px;color:#a6e1cc}b{color:#076653}summary{cursor:pointer;font-weight:bold}details{padding:12px 0}
figure{margin:20px 0;padding:18px;background:white;text-align:center;border-radius:14px}
figure div{padding:9px;border-radius:9px;background:#e6f3ee}figure .out{background:#f9edd9}figure .grid{display:grid;grid-template-columns:1fr 1fr;gap:8px;background:none;padding:0}
figcaption{font-size:14px;text-align:left;color:#49625d;margin-top:10px}.tag{color:#99612e;font-weight:700}
@media(max-width:550px){body{font-size:16px}main{padding:13px}article,figure,section,header{padding:15px}h2{font-size:21px}nav{gap:12px}}
@media print{nav{display:none}body{background:white;font-size:11pt}header,small{color:#153640}h2,h3{break-after:avoid}figure,p{break-inside:avoid}main{padding:0}}
</style><main>'''
def link_from(folder,path):
    from os.path import relpath
    from urllib.parse import quote
    return quote(Path(relpath(path,folder)).as_posix())

def original(x):
    from project_settings import pdf_folder
    return pdf_folder('盘前')/Path(x['原件']).name

def original_link(folder,x):
    file=original(x)
    return f'<a href="{link_from(folder,file)}">原预测</a>' if file.is_file() else ''

def report_index(D,s,write):
    """Group reader files independently of the knowledge records."""
    from project_settings import pdf_dir,config,pdf_folder
    root=pdf_dir()
    root.mkdir(parents=True,exist_ok=True)
    entries=defaultdict(list)
    listing=[markup('GS_S · 阅读报告'),'<header><small>GS_S　/　PDF</small><h1>阅读报告</h1>按研究日期排列，点击标题打开 PDF。</header>']
    first=s['events'][0]
    sealed=original(first)
    for kind in config()['pdf_folders']:
        folder=pdf_folder(kind)
        for file in sorted(folder.glob('*.pdf')):
            if file==sealed:
                key,title=first['日期'],'盘前原版'
            elif match:=re.fullmatch(r'(\d{4})(\d{2})(\d{2})_(.+)',file.stem):
                y,m,d,title=match.groups()
                key=f'{y}-{m}-{d}'
            elif re.fullmatch(r'\d{4}-\d{2}-\d{2}',file.stem):
                key,title=file.stem,folder.name
            else:
                key,title='',file.stem
            entries[key].append((file,html.escape(title)))
    editions=defaultdict(list)
    for day,items in sorted(entries.items(),reverse=True):
        listing.append('<section><h2>'+ (day or '其他报告')+'</h2>')
        for file,title in items:
            listing.append(f'<p><b>{html.escape(file.parent.name)}</b>　<a href="{link_from(root,file)}">{title}</a></p>')
            if day:
                editions[day].append(f'<a href="{link_from(D,file)}">PDF · {title}</a>')
        listing.append('</section>')
    if not entries:listing.append('<p>尚无阅读报告。</p>')
    write(root/'报告目录.html','\n'.join(listing)+'</main></html>')
    return editions

def reading(D,write):
    src=D/'黑箱认识论.md'
    if not src.exists():return
    lines=src.read_text(encoding='utf8').splitlines()
    from project_settings import local
    source=local('method_source')
    book=link_from(D,source)
    chapter=f'<a href="{book}">第五章原页</a>' if source.is_file() else ''
    out=[markup('GS_S · 黑箱认识论'),'<header><small>GS_S　 /　 研究方法　 02</small><h1>'+lines[0][2:]+'</h1>'+lines[1]+'</header>',
        '<nav><a href="打开知识节点.html">知识节点</a>'+chapter+'<a href="#s5.2">反馈图</a><a href="#exercise">网安练习</a><a href="每日档案.html">检验记录</a></nav>']
    pages=[2,10,12,15,20,24,27,33]
    for line in lines[2:]:
        if not line:continue
        if line.startswith('## '):out.append('<h2'+(' id="exercise"' if '三　' in line else '')+'>'+html.escape(line[3:])+'</h2>')
        elif line.startswith('### '):
            ix=re.match(r'### 5\.(\d)',line)
            if ix:
                i=int(ix[1]);out.append(f'<h3 id="s5.{i}">{line[4:]}</h3>')
                num=pages[i-1]
                if i==2:
                    out.append('''<figure><div><b>D　研究者</b><br>固定问题、时间与证据边界</div>
                    ↓　同一交易日，两条独立记录　↓
                    <div class="grid"><div><b>A　实际披露</b><br>主帖、图、作者补述<br>实际做了什么？</div><div class="out"><b>B　封存模型</b><br>初判、盘前、触发条件<br>预计会做什么？</div></div>
                    ↘　　　↙<div><b>C　逐项比较</b><br>动作、标的、时间、手法、理由</div>↓<div class="grid">
                    <div>可以判断<br><b>修订 B → 下次再验证</b></div><div class="out">证据不足<br><b>回到 D → 补观察</b></div></div>
                    <figcaption>据图 5.3 改绘。A 只取能观察到的部分。右下角是针对披露不完整加的检查，修正只作用于之后的版本。</figcaption></figure>''')
                figs={1:'图 5.1',2:'图 5.3',7:'图 5.4 与 5.5'}
                if source.is_file():out.append(f'<a href="{book}#page={num}">对照原书 · {figs.get(i,"第 5."+str(i)+" 节")}</a>'+('　<a href="'+book+'#page=8">图 5.2</a>' if i==1 else ''))
            elif line.startswith('### 再揭示'):out.append('<details><summary>先想好自己的答案，再展开披露与分时</summary>')
            else:
                if line.startswith('### 下一次'):out.append('</details>')
                out.append('<h3>'+html.escape(line[4:])+'</h3>')
        elif line.startswith('> '):out.append('<aside>'+html.escape(line[2:])+'</aside>')
        elif line.startswith('- '):out.append('<p>•　'+html.escape(line[2:])+'</p>')
        else:out.append('<p>'+html.escape(line)+'</p>')
    write(D/'黑箱认识论.html','\n'.join(out)+'</main></html>')

def reports(D,s,write,show):
    reading(D,write)
    for directory in {archive(x['类型']) for x in s['events']}:
        directory.mkdir(exist_ok=True,parents=True)
    esc=html.escape
    index=[markup('GS_S · 每日档案'),'<header><small>GS_S　 /　 检验记录</small><h1>我们学到了什么？</h1>先看哪些能判断，再看猜对几次。历史复盘与提前封存的结果分开。</header><nav><a href="打开知识节点.html">知识节点</a><a href="黑箱认识论.html">第五章与操作方法</a></nav>']
    index+=['<article>']+['<p>'+esc(line)+'</p>' for line in summary(s)]+['</article>']
    days=defaultdict(list)
    for i,x in enumerate(s['events'],1):
        days[x['日期']].append((i,x))
    labels={'预测':'盘前定稿','初判':'收盘初判','起点':'原始复盘 · 不计入前瞻'}
    editions=report_index(D,s,write)
    for key in editions:days.setdefault(key,[])
    for d,items in sorted(days.items(),reverse=True):
        links=list(editions[d])
        for i,x in items:
            t=x['类型']; directory=archive(t); tag=labels.get(t,t)
            f=f'{d}_{i:05d}_{t}.html'
            when,v=s['meta'][i-1]
            links.append(f'<a href="{directory.name}/{f}">{tag} · {i:05d}</a>')
            body=[markup(d+' · '+tag),f'<header><small>GS_S　 /　 {d}　 /　 {i:05d}</small><h1>{tag}</h1>{v}　·　写入 {when[:19].replace("T"," ")} 北京时间</header>',
                  '<nav><a href="../每日档案.html">全部档案</a><a href="../黑箱认识论.html">研究方法</a><a href="../打开知识节点.html">当前理解</a></nav>']
            if t in ('初判','预测'):
                body.append('<aside><b>最可能的动作</b>　'+esc(x['首选动作']+' · '+x['首选标的'])+'<br><b>买入单选</b>　'+esc(x['买入单选'])+'　·　主观把握 '+esc(x['买入把握百分数'])+'%<br><b>卖出单选</b>　'+esc(x['卖出单选'])+'</aside>')
            if t in ('核验','补证'):
                for stage,group,k in [('收盘',s['firsts'],'初判买入核验'),('盘前',s['plans'],'买入核验')]:
                    if d in group:
                        body.append(f'<aside>{stage}买入单选　{esc(group[d]["买入单选"])} → {esc(x[k])}</aside>')
            if t=='起点':body.append('<nav>'+original_link(directory,x)+'<a href="../01_理解/2026/逐句研究/1221/开盘复盘.html">截图与分钟证据</a></nav>')
            body.append('<article>')
            for key,value in x.items():
                if key in ('日期','类型','原件摘要','原件'):continue
                if key=='时效对照':
                    body.append('<h2>近期证据怎样改变选择？</h2><aside>'+esc(score_text(value))+'</aside>')
                    for k,v in value.items():
                        if k=='分层':
                            for label,weight in PROFILES[value['版本']].items():
                                row=v[label]
                                body.append(f'<p><b>{label} · {weight}%　{row["倾向"]}</b>　{esc(row["理由"])}</p>')
                        else:body.append('<p><b>'+esc(k)+'</b>　'+esc(v)+'</p>')
                elif key=='条件预案':
                    body.append('<h2>什么情况下会改变计划？</h2>')
                    for j,row in enumerate(value,1):
                        body.append(f'<section><b>场景 {j}</b>')
                        for field,val in row.items():body.append('<p><b>'+esc(field)+'</b>　'+esc(val)+'</p>')
                        body.append('</section>')
                else:body.append('<p><b>'+esc(key)+'</b>　'+esc(show(value))+'</p>')
            body.append('</article>研究对象为 GS_S 的公开行为。不能据此判断其未披露的实际仓位。</main></html>')
            write(directory/f,'\n'.join(body))
        index.append(f'<section><b>{d}</b><nav>'+' '.join(links)+'</nav>')
        if d in s['reviews']:
            r=s['reviews'][d]
            index.append('<p>'+esc(r.get('本次学到',r['偏差']))+'</p>')
        index.append('</section>')
    write(D/'每日档案.html','\n'.join(index)+'</main></html>')
