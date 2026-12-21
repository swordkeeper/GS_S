from verify import *
from entries import enrich,crosscheck
from context26 import context
context()
crosscheck(enrich())
import base64
checks()
get_sell()
from deep import enrich_deep
enrich_deep(A,M)
from linecase import enrich_linecase
enrich_linecase(A,P)
def E(v):return html.escape(str(v))
def inline(s):
 s=re.sub(r'\*\*(.+?)\*\*',r'<strong>\1</strong>',E(s))
 def L(m):
  title,href=m.groups()
  if '#d' in href and not href.startswith('https:'):
   assert href[-4:] in D
   return f'<a href="#d{href[-4:]}">{title}</a>'
  return f'<a rel="noreferrer" target="_blank" href="{href}">{title}</a>'
 return re.sub(r'\[([^\]]+)\]\(([^)]+)\)',L,s)
out=[];outline=[];tableopen=False
for line in Path('总报告.md').read_text(encoding='utf-8').splitlines():
 if tableopen and not line.startswith('|'):
  out.append('</tbody></table></div>');tableopen=False
 if not line:continue
 if line.startswith('# '):out.append('<div class="topline">GS_S　 /　年度研究笔记　·　2026</div><h1>'+inline(line[2:])+'</h1>')
 elif line.startswith('## '):
  if outline:out.append('</section>')
  key='s'+str(len(outline)+1);outline.append((key,line[3:]));out.append('<section id="'+key+'"><h2>'+inline(line[3:])+'</h2>')
 elif line.startswith('### '):out.append('<h3>'+inline(line[4:])+'</h3>')
 elif line.startswith('|'):
  if '| ---' in line:continue
  cols=[inline(s.strip()) for s in line.strip('|').split('|')]
  if not tableopen:
   tableopen=True;out.append('<div class="sc"><table><thead><tr><th>'+'</th><th>'.join(cols)+'</th></tr></thead><tbody>')
  else:out.append('<tr><td>'+'</td><td>'.join(cols)+'</td></tr>')
 else:out.append('<p>'+inline(line)+'</p>')
out.append('</section><button data-day="0105">查看逐篇资料 →</button>')
assert len(outline)==12
ms={l[:2]:l[3:].split('|') for l in Path('底稿/月度.txt').read_text(encoding='utf8').splitlines() if l}
for m,s in ms.items():assert all(t in D for t in s[2].split())
pics={p.stem:base64.b64encode(p.read_bytes()).decode() for p in Path('底稿/看图').glob('*.jpg') if p.stem[:4] in D}
assert len(pics)==264
for a in A:
 count=sum('image' in t for t in a['body'])+sum(len(json.loads(c['images'])) for c in a['cs'])
 assert all(a['key']+'_'+str(i+1) in pics for i in range(count))
source=[v['url'] for v in K]
payload=json.dumps(dict(A=A,M=M,ms=ms,pics=pics,summary='\n'.join(out),outline=outline,sources=source),separators=(',',':'),ensure_ascii=False).replace('<',r'\u003c')
page=Path('工具/reader.html').read_text(encoding='utf8').replace('__DATA__',payload)
Path('逐篇研究.html').write_text(page,encoding='utf8')
def pct(x):return '—' if x==None else f'{x:+.2f}%'
def report(x):return f"[{x['day']} 复盘]({x['url']})　涨停 {x['up']}，炸板 {x['fail']}，复算封板率 {x['calc']}%" + ('（报道值有差异）' if x['warn'] else '') + ('，成交额约'+x['amt'] if x.get('amt') else '') + ('，强股举例 '+x['example'] if x.get('example') else '')
Path('按月阅读').mkdir(exist_ok=True)
for m,group in months.items():
 title,intro,route=ms[m]
 b=[f'# {m} 月　{title}',intro,'**建议连读**　'+' → '.join('['+k[2:]+'日](../逐篇研究.html#d'+k+')' for k in route.split()),'本月共 '+str(len(group))+' 篇。#数字为原帖序号。下表的今开、今收均相对上一有报价日收盘，次开相对今日收盘。对照与待证均不作为已成交。原图、完整问答和日线来源见离线阅读版。']
 for a in group:
  day=a['day'];k=a['key'];p=M[a['pre']];x=M.get(day)
  b.extend(['## '+day+'　'+a['clock']+'　'+a['title'],f"[原帖]({a['link']}) · [图、留言与价格核对](../逐篇研究.html#d{k}) · {a['tag']}",'前一交易日　'+report(p)+'，上证 '+pct(p['idx'][0][3])+'，创业板 '+pct(p['idx'][1][3])+'。近'+str(len(p['series']))+'日涨停家数 '+ ' → '.join(map(str,p['series']))+'。'])
  if x and a['clock']>='09:30':b.append('今日开盘　上证 '+pct(x['idx'][0][2])+'，创业板 '+pct(x['idx'][1][2])+'。')
  b.append(a['note'])
  if 'deep' in a:
   b.append('### 近月精读 · '+a['deep']['title'])
   b.extend('**'+h+'**　'+w for h,w in a['deep']['parts'])
  for n,h,w,f,j in a.get('entry',[]):
   b.append('**'+n+' · '+h+'**　'+w+'。'+('['+f[:2]+'月'+f[2:]+'日 '+j+'](../逐篇研究.html#d'+f+')' if f!='-' else '本轮未定位明确后续。'))
  for n,j,w in a.get('extra',[]):
   b.append('**跨帖持仓核对 · '+n+'**　'+w+' [次篇核对](../逐篇研究.html#d'+j+')。这条单列，不计入主样本。')
  if x:b.append('收盘后核对　'+report(x)+'，上证 '+pct(x['idx'][0][3])+'，创业板 '+pct(x['idx'][1][3])+'。')
  if a['stocks']:
   lines=['| 标的 | 记录 | 今开 | 今收 | 次开 |','| --- | --- | --- | --- | --- |']
   for y in a['stocks']:
    lines.append('| '+' | '.join([y['n'],y['a'],pct(y.get('gap')),pct(y.get('change')),pct(y.get('no'))])+' |')
   b.append('\n'.join(lines))
  s=[]
  for i in dict.fromkeys(re.findall(r'#(\d+)',a['note'])):
   r=a['cs'][int(i)-1]
   if r['a'] and r['t']:s.append('> 作者 #'+i+'　'+r['t'].replace('\n',' '))
  if s:b.append('\n>\n'.join(s))
 Path('按月阅读/'+m+'月.md').write_text('\n\n'.join(b)+'\n',encoding='utf8')
print('built',len(payload),len(pics),len(outline),'月稿',len(months))
