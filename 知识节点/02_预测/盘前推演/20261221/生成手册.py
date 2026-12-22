# -*- coding:utf-8 -*-
"""离线重建研究手册。Python 3.10+ 与 playwright，需可用的 Chrome 或 Chromium。"""
import json,csv,os,datetime,html
from pathlib import Path
from collections import Counter
root=Path(__file__).resolve().parent
project=root.parents[3]


import sys
sys.path.insert(0,str(project/'源码'/'src'))
import project_settings as cfg
research=cfg.local('research')
data=research/'逐句研究'/'1218'
output=cfg.pdf_folder('盘前')
output.mkdir(exist_ok=True,parents=True)
load=lambda file:json.loads(file.read_text('utf8'))
posts=load(research/'底稿'/'posts.json')
def series(n):
    f=data/(n+'.json')
    return load(f if f.exists() else root/'周五分时'/(n+'.json'))
def minutes(name):
    z=series(name)['rows']
    a=[i for i in z if i['day'].startswith('2026-12-18')]
    return float(z[z.index(a[0])-1]['close']),a
def monday(x):return datetime.date.fromisoformat(x).weekday()==0
days={p['day']:p for p in posts.values() if monday(p['day'])}
with (data/'全年板位.tsv').open(encoding='utf-8-sig') as f:
    rows=[r for r in csv.DictReader(f,delimiter='\t') if monday(r['文章日期'])]
recent=[r for r in rows if r['文章日期']>='2026-09']
assert [len(days),len(set(i['文章日期'] for i in rows)),len(rows),len(recent),len(set(i['文章日期'] for i in recent))]==[45,26,32,11,9]
assert Counter(r['当日尝试第几板'] for r in recent)=={'1':2,'2':6,'3':2,'0':1}
with (root/'周一对照.tsv').open('w',encoding='utf-8-sig',newline='') as f:
    w=csv.writer(f,delimiter='\t')
    w.writerow(('有帖周一','发帖时刻','标题','标的及当日触板层级（0为未触板，非买点）','原文'))
    for day,p in sorted(days.items()):
        w.writerow([day,p['clock'],p['title'],'、'.join(r['标的']+' / '+r['当日尝试第几板'] for r in rows if r['文章日期']==day) or '未提取到相关普通股交易，仓位未知',p['url']])
with (root/'周五对照.tsv').open('w',encoding='utf-8-sig',newline='') as f:
    w=csv.writer(f,delimiter='\t')
    w.writerow(('名称','前收','开盘','09:31','09:33','09:37','09:45','10:20','10:46','10:51','11:30','收盘','最高','最高出现的分钟','成交额（亿）','滚动来源（历史数据查本地快照）'))
    for n in '峨眉山A 西安饮食 海汽集团 海南发展 电科网安 东信和平 电科芯片 中广核技 兰石重装 海陆重工 百利电气 太极股份 海能达 茂硕电源 海洋王 国光电器 汇源通信 巨轮智能 北特科技 鸣志电器 新易盛 中际旭创 天孚通信 荣联科技'.split():
        y,b=minutes(n)
        h=max(float(r['high']) for r in b)
        w.writerow([n,y,b[0]['open']]+[r['close'] for r in b if r['day'][11:16] in '09:31 09:33 09:37 09:45 10:20 10:46 10:51 11:30 15:00'.split()]+[h,' '.join(r['day'][11:16] for r in b if float(r['high'])==h)[:80],round(sum(float(r['amount']) for r in b)/1e8,2),series(n)['url']])
css="""
@page{size:610px 1096px;margin:0}
*{box-sizing:border-box}body{margin:0;color:#182f3a;background:#dfe8e7;font-family:"Microsoft YaHei","Noto Sans CJK SC",sans-serif;font-variant-numeric:tabular-nums}
section{position:relative;margin:22px auto;width:610px;height:1096px;background:#fffefa;padding:30px 35px 0;break-after:page;break-inside:avoid}
section:last-child{break-after:auto}
@media print{body{background:#fff}section{margin:0}*{print-color-adjust:exact;-webkit-print-color-adjust:exact}}
header,footer,.legend{display:flex;align-items:center;justify-content:space-between}
header{color:#12655e;font-weight:700;font-size:15px;letter-spacing:1px;padding-bottom:13px;border-bottom:2px solid #176962}
header span{color:#4a646e;font-weight:400;letter-spacing:.6px}header b{letter-spacing:2px}
main{font-size:19px;line-height:1.6;display:flow-root;text-align:justify;overflow-wrap:break-word}
h1{font-size:31px;letter-spacing:-.45px;line-height:1.32;text-align:left;color:#102f3e;margin:20px 0 12px}
h2{font-size:21px;color:#076b61;line-height:1.45;margin:17px 0 6px;text-align:left}
p{margin:6px 0 11px}b,strong{font-weight:700}strong{color:#075b54}
em{color:#9b4224;font-weight:700;font-style:normal}
.lead{font-size:20px;line-height:1.58;color:#3f5762;margin-bottom:16px}
.call{background:#e6f3ed;color:#143f40;padding:13px 16px;margin:14px 0;border-left:4px solid #157669;line-height:1.55}
.warn{border-color:#b95937;background:#fff0e5;color:#633621}
.box{background:#103944;color:#fffefa;padding:18px 21px 20px;margin:16px 0 17px;line-height:1.6}
.box div{font-size:15px;font-weight:700;color:#9ee4cf;letter-spacing:2px}
.box b{font-size:30px;display:block;margin:3px 0 6px;letter-spacing:.2px}
table{border-spacing:0;border-collapse:collapse;font-size:.946em;width:100%;margin:12px 0 14px;line-height:1.53;text-align:left}
th,td{padding:8px 9px;vertical-align:top;border-bottom:1px solid #d3deda}
th{background:#e4efed;color:#235652;font-size:.945em}
td:first-child,th:first-child{font-weight:700;color:#125f58;white-space:nowrap}
td:last-child{padding-right:3px}
tr:nth-child(even){background:#f6f8f6}
.num td,.num th{text-align:right;white-space:nowrap}.num td:first-child,.num th:first-child{text-align:left}
.num td:last-child,.num th:last-child{padding-right:9px}
small,.fine{font-size:16px;color:#46616b;text-align:left;line-height:1.58}
footer{position:absolute;left:35px;right:35px;bottom:20px;padding-top:10px;border-top:1px solid #aabfb9;color:#546d73;line-height:1.55;font-size:14px}
footer div{max-width:472px}footer b{font:700 16px Arial;color:#17655e}a{color:#0c665d;text-decoration:underline;text-underline-offset:3px}
hr{border:none;border-top:1px solid #ccdbd7;margin:15px 0}
.legend{font-size:16px;font-weight:700;margin:12px 0 0}.chart{margin:0 -2px}.chart svg{display:block;width:100%}
.mast{font-size:37px;line-height:1.35;margin:21px 0 10px;letter-spacing:-.6px}
.meter{display:flex;background:#f0f4f3;margin:14px 0 12px;padding:14px 0;text-align:center}
.meter div{flex:1;color:#35555e;font-size:15px;border-right:1px solid #bbcfcb}
.meter div:last-child{border:0}.meter b{display:block;font:700 30px Arial;color:#105e56;margin-bottom:6px}
"""
links={
'周五复盘':'https://api3.cls.cn/share/article/2566195?app=&os=CailianpressWeb&sv=846',
'涨停封单':'https://stock.cngold.org/c/2026-12-18/c10953655.html',
'美股':'https://www.cls.cn/detail/2566695',
'油轮消息':'https://www.news.cn/world/20261220/33ca76e5402d4fbca3f763f2e8310155/c.html',
'工信部':'https://wap.miit.gov.cn/jgsj/kjs/wjfb/art/2026/art_07ac797da30e4e739883264e1f5e65be.html',
'天轶发布':'https://m.cls.cn/detail/2566860',
'外交部':'https://www.mfa.gov.cn/web/wjb_673085/zzjg_673183/xws_674681/xgxw_674683/202612/t20261219_12082983.shtml',
'海南六项措施':'https://www.nia.gov.cn/n741440/n741542/c1832135/content.html',
'周六通关报道':'https://hi.people.com.cn/n2/2026/1219/c231190-41783769.html',
'中广核技公告':'https://www.cfi.net.cn/p20261218002825.html',
'茂硕公告':'https://vip.stock.finance.sina.com.cn/corp/view/vCB_AllBulletinDetail.php?id=12771360&stockid=002660',
'美股周四':'https://www.cls.cn/detail/2565533'}
def a(key):
    if key in posts:
        url=posts[key]['url']
        label=key[:2]+'/'+key[2:]+' 原帖'
    else:label=key;url=links[key]
    return '<a href="'+html.escape(url,quote=True)+'">'+label+'</a>'
pages=[]
def page(tag,content,sources,extra=''):
    n=len(pages)+1
    ref='　'.join(a(k) for k in sources.split())
    pages.append(f'<section><header><b>GS_S　/　{tag}</b><span>2026.12.21　周一盘前</span></header><main>{content}</main><footer><div>{extra+("<br>" if extra else "")}{ref}</div><b>{n:02d} / 08</b></footer></section>')
def graph():
    line=['<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 540 182" role="img" aria-label="当日开盘至第七分钟涨幅走势">']
    def x(i):return 51+65*i
    def y(v):return 108-8.7*v
    def label(x,y,v,c='#46616b',anc='middle'):
        line.append(f'<text x="{x}" y="{y}" font-family="Arial,Microsoft YaHei" fill="{c}" font-size="14" text-anchor="{anc}">{v}</text>')
    for val in [-5,0,5,10]:
        line.append(f'<path d="M48 {y(val)}H519" stroke="#{"96afab" if val==0 else "dbe5e2"}" fill="none"/>')
        label(40,y(val)+5,str(val)+'%',anc='end')
    for i in range(8): label(x(i),176,'开盘' if not i else '9:3'+str(i))
    for n,c in [('峨眉山A','#067467'),('西安饮食','#b7542f')]:
        z,b=minutes(n)
        values=[(float(p)/z-1)*100 for p in [b[0]['open']]+[r['close'] for r in b[:7]]]
        points=' '.join(f'{x(i)},{y(v)}' for i,v in enumerate(values))
        line.append(f'<polyline points="{points}" fill="none" stroke="{c}" stroke-width="3.2"/>')
        for i,v in enumerate(values):
            line.append(f'<circle cx="{x(i)}" cy="{y(v)}" r="4.1" fill="{c}" stroke="#ffffff" stroke-width="1"/>')
        label(x(1)+2,y(values[1])+(-12 if n=='峨眉山A' else 21),f'{values[1]:+.2f}%',c)
    return ''.join(line)+'</svg>'
page('盘前判断',"""
<h1 class="mast">周一，GS_S 会打哪个板？</h1>
<p class="lead">我偏向他会试着做一笔，最可能是早盘争夺主动权的二板。如果强票买不到，我把“只处理旧仓”排在“另找跟风票”前面。真正空仓的条件更苛刻。</p>
<div class="box"><div>只押一个最可能的新仓　/　判断把握中低</div>
<b>峨眉山A　000888</b>
周五反包后的一进二。海南前排继续有溢价，西安饮食没有抢走主动，峨眉又能在抛单出来后率先封住。三件事同时出现，我才押他会排板或扫回封。</div>
<h2>第一眼看谁，和最后买到谁，可能不同</h2>
<table><tr><th>周一的实际变化</th><th>我猜他的动作</th></tr>
<tr><td>消费延续，科技冲高回落</td><td>先盯峨眉。若一字买不到，不自动顺延到西安或商超。</td></tr>
<tr><td>消费失速，科技有梯队</td><td>海能达二进三可能有排单。太极股份主动反超时，才改猜太极。</td></tr>
<tr><td>高标双杀，反包也低开低走</td><td>先看中广核技和电科网安。若两笔都撤掉又没补仓，才考虑空仓。</td></tr></table>
<div class="call"><strong>我最担心猜错的地方</strong>　峨眉已修复了整整一天。若周一只剩老抱团自救，海南新面孔反而更强，他完全可能跳过这只人气股。这个反例比“消费涨没涨”更有用。</div>
<p class="fine">北京时间 12 月 20 日晚定稿。研究对象是公开发帖者可能采取的行动。没有实时账户、挂单或周一数据，以下均为事前假设，不构成买卖建议。</p>
""",'1218 1215 1116 周五复盘','依据　本人原帖、作者回复、你的逐句复盘与 12 月 18 日分时。')
page('交易习惯',"""
<h1>周一有多大可能出手？</h1>
<p class="lead">先从他自己讲过的两种买法出发。11 月 16 日他把分歧日留下的活口，与次日开盘抢最主动的票分开讲。周五已经买了中广核技，周一他同时站在两个位置上。</p>
<div class="meter"><div><b>26 / 45</b>今年有交易线索的周一</div><div><b>9 / 14</b>9 月以来的周一</div><div><b>8 / 11</b>近期标的当天触二或三板</div></div>
<p>9 月以来这 11 笔里，6 笔当天碰二板，2 笔碰三板，2 笔碰首板，1 笔没触板。全年 32 笔周一样本里没有一笔当天触及四板或以上。<strong>所以我把国光、汇源放在判断市场能否接力的位置，优先猜他买下一档。</strong></p>
<h2>同样是买不到，他有三种后续动作</h2>
<table><tr><th>原帖</th><th>当时怎么做</th><th>对本周一的约束</th></tr>
<tr><td>09/07</td><td>百大上下都有同伴，竞价后排队。后来扫了换手三板。</td><td>允许换方向，但第二只得有自己能站住的位置。</td></tr>
<tr><td>10/12</td><td>排时万回封，又说与九阳互卡、后排不跟，撤了。</td><td>两只轮流抢，板块不响应，排上也可能撤。</td></tr>
<tr><td>12/14</td><td>顶九安，另做消费叠加 DS 的弹性二板，炸了。</td><td>他会退而求其次，也会明确反省这类交易。</td></tr></table>
<p><em>为什么不能报一个空仓概率？</em>　12 月 11 日他有旧仓却不敢开新仓。11 月 30 日早文还没开出去，第 13 条作者回复已经提到买了润和。早帖、成交、全天仓位是三件事。</p>
<p class="fine">样本截至 12/18。按有文章的周一及可辨认的普通股新开、加仓线索统计。触板按当日日线，无法证明成交价。没有全部候选及未成交委托，比例不代表胜率或周一概率。</p>
""",'1116 0907 1012 1214 1211 1130','复算入口　迁移包内《周一对照.tsv》及《全年板位.tsv》。')
page('旧仓去留',"""
<h1>同样低开，他更可能先卖哪只？</h1>
<p class="lead">12 月 18 日 10:21，他写明卖出电科芯片、九安，仍拿网安，新开中广核。下面假设周五午后仓位没变。若他后来披露已卖，相应分支直接作废。</p>
<h2>中广核技　000881　我更担心它先掉队</h2>
<p>周四兰石重装先板。周五中广核技从 6.66 元起步，首分钟就摸到 6.88 元，作者第 7 条回复特意说“中广核超预期”。13:07 一度开至 6.78 元，当分钟收回涨停。海陆重工封住首板，兰石却落回 6.57 元。周五交给中广核技的是领涨位置。</p>
<div class="call"><strong>周一最差的组合</strong>　海陆继续强，兰石修复，中广核技反而等它们拉起才跟。即使红开，我也偏向他会借冲高兑现。12 月 7 日中电鑫龙开输同伴，他等到第二次炸板才走。若中广核先封、另外两只跟上，则更可能留。</div>
<h2>电科网安　002268　更可能先看一次回流</h2>
<p>周五 10:06 网安已摸到 28.60，10:20 回到 27.89。发帖后东信 10:46、太极 10:51 先后触板。网安 11:00 又摸 28.60，仍差两分钱，最终收 27.57，低于全天成交均价约 27.74。成交额从 31.72 亿增至 53.28 亿。</p>
<p><strong>同伴封板，老核心两次冲不过去。</strong> 周一若东信、太极继续加速，网安反抽仍越不过周五均价又跌破当天均价，我更偏向他减仓。反过来，网安主动收复 27.74，再带同伴上攻，才像他愿意多等的总龙。28.60 只是观察前高。</p>
<p class="fine">若两只同弱，谁更早丢掉相对位置谁更危险。没有他的成本和仓位，不能把分时价位当成止损线。12/08 他曾先卖一半华胜，12/10 则在常山破均线后卖出电科。</p>
""",'1218 1207 1208 1210 中广核技公告','新浪分时快照。10:21 后的走势只用于推演周一。')
page('消费争位',f"""
<h1>为什么先猜峨眉山A，没猜西安？</h1>
<p>你抓到了周五峨眉更强。这里我想多问一步。峨眉周三跌停、周四又跌 5.09%，西安周四反弹 5.69%。周五从相近的低开出发，急着兑现的人本来就可能不同。</p>
<div class="legend"><span>12 月 18 日　相对前收</span><span><strong>● 峨眉山A</strong>　　 <em>● 西安饮食</em></span></div>
<div class="chart">{graph()}</div>
<p>海汽集团 09:31 触板，海南发展 09:33 跟上。峨眉也在 09:33 封到 14.96 元，此后未见开板。西安 09:37 才摸板，10:30 那一分钟仍有低于板价的成交。两只分别成交 8.00 亿和 15.96 亿，封单约 2.35 亿和 0.39 亿。峨眉成交额较周四的 24.20 亿少了约三分之二。卖压递延到周一的可能也得防。</p>
<h2>关键在周一谁替周五追进去的人赚钱</h2>
<p>12 月 15 日 GS_S 已讲过峨眉接替西安打高度，但他当天选了低位中兴商业，被炸进去。周五峨眉抢回了关注，周一若海汽或海南发展继续强，西安有承接却抢不走第一，峨眉第一次遇到卖单仍率先回封，我才更相信他会做这只二板。</p>
<div class="call warn"><em>推翻首选的两种盘面</em>　西安先拉过开盘价并带起同伴，峨眉反复开板，说明地位重排。或者海南前排封死而两只老票都冲高翻绿，说明钱只买海南。两种情况都取消原猜测，不能把海南强直接算成峨眉强。</div>
""",'1215 1218 海南六项措施 周六通关报道 涨停封单','开盘与分钟收盘价。09:31 为首根分钟线，无法判断逐秒先后。')
links['海能达公告']='https://static.cninfo.com.cn/finalpage/2026-12-19/1225735190.PDF#page=2'
page('科技接力',"""
<h1>海能达最强时，反而很难买到</h1>
<p class="lead">12 月 17 日 GS_S 判断国光次日有一字预期，又说顾虑历史股性，秒板不敢去。能提前看出强度，与愿意承担开板后抛压，是两个独立判断。</p>
<table class="num"><tr><th>周五二板</th><th>周四成交</th><th>周五成交</th><th>收盘封单</th></tr>
<tr><td>海能达 002583</td><td>5.32 亿</td><td>2.24 亿</td><td>2.97 亿</td></tr>
<tr><td>太极股份 002368</td><td>2.92 亿</td><td>9.32 亿</td><td>0.35 亿</td></tr></table>
<h2>海能达需要解释的是，为什么突然买得到了</h2>
<p>周五一字缩量，周一再封死符合预期，我只猜他可能排。公司的异动公告仍提示诉讼进展有不确定性。若竞价就放开，国光走弱，网安也往下，他能轻松买到反而要警惕。若国光稳，网安回升，海能达开板后迅速吃掉抛单，才更像有分歧的换手三板。</p>
<h2>太极股份需要解释的是，为什么突然轮到它</h2>
<p>周五高开 3.53%，09:35 只剩 0.69%。东信和平从低开 2.98% 到 10:46 反包，太极晚五分钟才封，13:35 还松过。单凭二板身位，很难说它主动。周一若东信在稳、网安不破位，太极却先于两者上攻、带起同伴并抢在松动的海能达之前回封，我才把太极提到第一。</p>
<div class="call warn"><em>如果海能达封死，东信抢先，太极最后才动？</em>　这时太极只是容易买到。若 GS_S 还留着网安，再买一只跟随票，会让两笔同时受制于一次回落。我更倾向他守旧仓。</div>
<p class="fine">原帖第 18 条“海能达也差几千手就排进去了”来自读者。没有证据表明 GS_S 周五排过它。这里只比较几个科技标的争夺短线资金的顺序，题材并不完全相同。</p>
""",'1217 1218 海能达公告 涨停封单','查证　12/17 作者回复第 4 条，12/18 读者留言第 18 条及分时快照。')
page('市场环境',"""
<h1>周五封得住，周一有人接吗？</h1>
<div class="meter"><div><b>50 / 67</b>当日摸板后封住</div><div><b>25%</b>连板晋级率</div><div><b>1.35 万亿</b>沪深成交额</div></div>
<p>按财联社口径，50 只涨停、17 只炸板。封板率约 75% 和连板晋级率 25% 的分母不同。前者说今天碰板能不能封住，后者更接近昨天涨停今天还有没有接力。周五超 3700 只下跌，创业板高开 1.32% 却收跌 1.19%。我不把盘中能封住当成隔天有溢价。</p>
<h2>先看两只三板怎么消化周五的卖单</h2>
<p><strong>国光电器</strong> 全天一字，最后一分钟成交约 1.14 亿，收盘封单约 0.35 亿。<strong>汇源通信</strong> 成交从 0.93 亿放到 5.82 亿，14:49 仍有板下成交，收盘封单约 0.24 亿。前者周一要证明抛单有人接，后者要证明换手后还有人愿意加价。</p>
<table><tr><th>周一竞价至首轮回落</th><th>我怎样调整对 GS_S 的判断</th></tr>
<tr><td>一只晋级，另一只温和</td><td>四板打开空间。海能达、太极等二进三更有吸引力。</td></tr>
<tr><td>两只都断，回落不深</td><td>二进三有机会成为最高板。只猜主动走出来的一只。</td></tr>
<tr><td>双双急跌，首开再补跌</td><td>若峨眉和西安也失守，优先防守。二板并不天然安全。</td></tr></table>
<p><em>为什么没把封单第一的茂硕电源列为首选？</em>　周五它以 3.35 亿排第一。若周一仍封死，很难成交。若开板，有同方向的新首板跟上，它又比海能达更早回封，我对二进三人选的排序就错了。仅看周五排单还缺这一步。</p>
""",'周五复盘 涨停封单 茂硕公告 1216','首开止步四板。成交额不等于净卖出，周五封单不保证隔日买盘。')
page('周末变化',"""
<h1>哪条消息能让他临时换方向？</h1>
<h2>01　周日的油轮消息最可能打乱顺序</h2>
<p>新华社报道，伊方称 19 日霍尔木兹海峡发生爆炸起火的油轮已达四艘。周五 A 股油服、航运本来就强，周五油价收盘也早于这条报道。周一若原油跳升后守住，通源石油等油服与招商南油、中远海能等油运在第一次回落后仍一起走强，我才上调他转向油运回封的可能。</p>
<p>3 月 2 日他看到油气竞价最强，盘中却扫军工的航天彩虹，没买进。3 日才写南油回封在排。若只有油气一字，油运冲高走低，我猜他仍看原来两条线。</p>
<h2>02　纳指再涨，先检验光模块能否守到 09:45</h2>
<p>美股周五纳指涨 1.92%，美光跌超 6%。上次纳指大涨后，新易盛、中际旭创、天孚通信周五分别高开 2.93%、2.18%、1.82%，09:45 却全部翻绿。若周一三只多数守住开盘价，成交同步放大，汇源也稳，消费抱团的吸引力就下降。</p>
<p>周六中方公布人工智能合作举措。若海外硬件又回落，而荣联科技、东信和网安逆势走强，我才把它读成资金仍愿留在国产线。政策本身不能替太极证明主动性。</p>
<h2>03　机器人有新品，海南有热度，两者要分开</h2>
<p>人形机器人标准指南周五 08:47 已公开，当天北特仍跌停。周六新增天轶 3.0 发布。只有北特止跌、首开修复、周五 09:47 封板的<strong>巨轮智能（002031）</strong>更早带人走强，我才考虑他去打一进二。它若孤军涨停，就不升级。</p>
<p class="fine">海南六项措施周四已公布，周六通关报道是实施反馈。周一消费要靠真实承接，不能把同一条政策当成两次新利好。</p>
""",'油轮消息 0302 0303 美股 外交部 工信部 天轶发布','海南消息见第 4 页，周五板块表现参见第 6 页。')
page('盘中核验',"""
<h1>周一开盘后，怎样判断我猜错了？</h1>
<p class="lead">分时记录当时能看到的事实。后来才出现的回封，不能拿来解释他先前为什么敢买。</p>
<table style="font-size:.895em"><tr><th>北京时间</th><th style="width:40%">当时记录什么</th><th>改变哪一个判断</th></tr>
<tr><td>09:25</td><td>国光、汇源是否双弱。中广核技与兰石、海陆谁先抢。</td><td>中广核技输给同伴，先猜处理旧仓，暂不判空仓。</td></tr>
<tr><td>09:31</td><td>海南前排和峨眉、西安分开记。谁先拉，谁靠同伴带动。</td><td>峨眉主动且海南有溢价，保留首选。西安反超则取消。</td></tr>
<tr><td>09:40</td><td>第一次开板后，海能达、太极谁先回封。网安和东信是在配合还是走弱。</td><td>海能达封死只猜排队。太极若跟随，不列入备选。</td></tr>
<tr><td>09:45</td><td>光模块对比开盘价及周五同期成交。油价和油运能否守住首轮回落。</td><td>科技或油运走强，消费防御理由削弱。别倒改早盘动机。</td></tr>
<tr><td>10:20 后</td><td>查正文、作者回复及次日补述。分开记排单、撤单、成交和旧仓。</td><td>没提就留空。读者买到、全天封板，都无法证明他本人买了。</td></tr></table>
<div class="box"><div>封存判断　/　只用事后披露检验</div>
<b style="font-size:23px">首选峨眉山A，其次是他不开新仓。</b>
若明确买的是其他票，首选就算猜错。若只排峨眉没有成交，只算意图猜中。若没有披露，记作未知。备选不补算命中。</div>
<p class="fine">信息截至 12 月 20 日晚。新闻和市场可能变化，涨停委托可能无法成交。请勿据此跟单。</p>
""",'1218 1130 1203 0914','页脚链接可查原文。离线请查迁移包中的对照表与研究网页。')
assert len(pages)==8
before='''<!doctype html><html lang="zh-CN"><head><meta charset="utf-8"><title>GS_S 周一盘前推演　2026 年 12 月 21 日</title><style>'''+css+'</style></head><body>'
file=root/'盘前推演.html'
file.write_text(before+''.join(pages)+'</body></html>',encoding='utf-8')
from playwright.sync_api import sync_playwright
with sync_playwright() as pw:
    chrome=cfg.browser()
    b=pw.chromium.launch(headless=True,**({'executable_path':str(chrome)} if chrome else {}))
    p=b.new_page()
    p.emulate_media(media='print')
    p.goto(file.as_uri())
    p.evaluate('document.fonts.ready')
    layout=p.evaluate("""()=>Array.from(document.querySelectorAll('section')).map(s=>{
        let m=s.querySelector("main"), ft=s.querySelector('footer');
        let gap=()=>ft.getBoundingClientRect().top-m.getBoundingClientRect().bottom;
        let size=19, lh=1.60;
        for(let i=0;gap()<10 && i<12;i++){
          size-=.15;lh-=.012;
          m.style.fontSize=size+'px';m.style.lineHeight=lh;
        }
        return [size.toFixed(2),lh.toFixed(2),Math.round(gap()),s.scrollWidth];
    })""")
    print('正文大小 / 行高 / 页脚留白 / 页宽',layout)
    if any(wh<0 or wide>610 for _,_,wh,wide in layout):raise ValueError('检查溢出')
    file.write_text('<!doctype html>'+p.content().split('<!DOCTYPE html>')[-1],encoding='utf8')
    p.pdf(path=str(output/'20261221_盘前推演重建版.pdf'),prefer_css_page_size=True,print_background=True)
    b.close()
