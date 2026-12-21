"""Offline replay. 5-minute bars are right-labelled in Beijing time."""
from pathlib import Path
from statistics import median
import csv,json,re
base=Path('近月精读')
def times():
 return [f'{v//60:02}:{v%60:02}' for start in (570,780) for v in range(start+5,start+121,5)]
def save(name,rows):
 with (base/name).open('w',encoding='utf-8-sig',newline='') as f:
  csv.writer(f,delimiter='\t').writerows(rows)
def observations(A):
 out=[['日期','标的','日线涨幅限制%','开盘%','距名义上限不超过1个百分点','次开%','来源']]
 groups={}
 for a in A:
  for x in a['stocks']:
   if x['k'] not in ('+','补') or not x.get('q'):continue
   near=x['gap']>=x['lvl']-1
   out.append([a['day'],x['n'],x['lvl'],x['gap'],'是' if near else '否',x['no'],x['url']])
   if x['no'] is not None:groups.setdefault((a['key']>='1118',near),[]).append(x['no'])
 assert len(out)==167
 for pair,v in groups.items():
  print('近月/近板',pair,len(v),sum(t>0 for t in v),sum(t==0 for t in v),median(v))
 assert [(len(v),sum(t>0 for t in v),round(median(v),3)) for v in (groups[i] for i in [(True,True),(True,False),(False,True),(False,False)])]==[(7,3,0),(12,9,4.155),(43,29,1.992),(103,58,0.893)]
 save('买入日开盘与次开.tsv',out)
def enrich_deep(A,M):
 observations(A)
 by={x['key']:x for x in A}
 notes={}
 for line in (base/'逐日.txt').read_text(encoding='utf8').splitlines():
  if not line.strip():continue
  if re.match(r'^\d{4}\|',line):
   k,title,names=line.split('|')
   assert k not in notes
   notes[k]=dict(title=title,names=names.split(),parts=[])
  else:
   a,b=line.split('|')
   for seq in re.findall(r'#(\d+)',b):
    assert by[k]['cs'][int(seq)-1]['a'] or (k,seq)==('1209','11'), (k,seq)
   notes[k]['parts'].append([a,b])
 keys=list(notes)
 assert keys==sorted((k for k in by if k>='1118'),reverse=True) and len(keys)==25
 bars={p.stem:json.loads(p.read_text(encoding='utf8')) for p in (base/'五分钟').glob('*.json')}
 t=times()
 raw=[['日期','发帖','名称','代码','时段截止','早于主帖','前收','开','高','低','收','涨跌%','量','额','当日累计均价估算','新浪滚动链接']]
 doc=['# GS_S 近月倒读 · 2026.12.18 → 11.18','25篇原文，446条留言中有115条为作者记录。23个交易日、2篇周末预案。页面方向从近到远，单篇先还原当时的选择，再单独核对后市。','[打开最新篇和原图](../逐篇研究.html#d1218) · [总报告与跨期比较](../总报告.md) · [逐笔统计](买入日开盘与次开.tsv) · [分时核对表](分时核对.tsv)',
 '时间为北京时间。发帖前一列严格早于主帖，收盘列只用于事后验证。开盘取第一根五分钟线开价，涨跌幅对前一交易日最后一根收盘。分时段内无法区分先后与排队成交。累计均价为个股当日累计成交额除以累计成交股数。ETF仅作风格参照。未标明时点的回复按补充材料处理。角色、心理与因果解释属于研究推断。#数字为留言序号。']
 for i,k in enumerate(keys):
  a=by[k];z=a['deep']=notes[k];d=a['day'];m=M.get(d);p=M[a['pre']]
  z['pos']=i+1
  z['older']=keys[i+1] if i+1<len(keys) else ''
  z['newer']=keys[i-1] if i else ''
  doc.extend([f"## {d}　{a['clock']}　《{a['title']}》",f"[原帖]({a['link']}) · [查看评论、原图与复盘](../逐篇研究.html#d{k}) · [前一个交易日 {p['day']}]({p['url']})　涨停{p['up']}、炸板{p['fail']}，近五日涨停数 "+' → '.join(map(str,p['series'])),f"### {z['title']}",a['note']])
  doc.extend('**'+h+'**　'+body for h,body in z['parts'])
  names=z.pop('names')
  if not m:
   assert not names
   continue
  z['cut']=cut=sum(v<a['clock'] for v in t)
  z['stamp']=stamp=t[cut-1]
  z['rows']=[]
  lines=['| 比较对象 | 开盘 | 09:35 | 09:45 | 发帖前 '+stamp+' | 事后收盘 |','| --- | ---: | ---: | ---: | ---: | ---: |']
  for n in dict.fromkeys(names+'沪指 创业板 芯片ETF 软件ETF 通信ETF 机器人ETF 消费ETF'.split()):
   info=bars[n];allrows=info['rows'];b=[r for r in allrows if r['day'][:10]==d]
   missing=['13:15'] if (k,n)==('1202','直真科技') else []
   assert [r['day'][11:16] for r in b]==[tm for tm in t if tm not in missing],(d,n,len(b))
   prev=allrows[allrows.index(b[0])-1]
   assert prev['day'][:10]==a['pre'],(n,d,prev)
   y=float(prev['close']);o=float(b[0]['open'])
   def pct(v):return round((float(v)/y-1)*100,4)
   arr=[];vol=amt=0
   for r in b:
    vol+=int(r['volume']);amt+=float(r['amount'])
    vw=round(amt/vol,4) if vol and not any(tm<r['day'][11:16] for tm in missing) and n not in ('沪指','创业板') else None
    when=r['day'][11:16]
    vals=[float(r[q]) for q in ('open','high','low','close')]
    raw.append([d,a['clock'],n,info['code'],when,'是' if when<a['clock'] else '否',y,*vals,pct(vals[-1]),r['volume'],r['amount'],vw,info['url']])
    arr.append([*vals,vw])
   for tm in missing:arr.insert(t.index(tm),None)
   z['rows'].append([n,info['url'],y,arr])
   lines.append('| ['+n+']('+info['url']+') | '+' | '.join(f'{pct(v):+.2f}%' for v in [o,arr[0][3],arr[2][3],arr[cut-1][3],arr[-1][3]])+' |')
  doc+=['\n'.join(lines),f"**收盘后复核**　[{m['title']}]({m['url']})　涨停{m['up']}、炸板{m['fail']}，创业板{m['idx'][1][3]:+.2f}%。"]
 doc+=['## 事件和数据的核对范围','[11月27日新华社国常会稿](https://www.news.cn/politics/leaders/20261127/a7c52bc55082444da343d42d738f28b8/c.html?s=1796052190802) · [12月17日核技术应用相关报道](https://www.cls.cn/detail/2564747) · [12月17日午间复盘](https://api3.cls.cn/share/article/2564625?app=&os=CailianpressWeb&sv=846)。发布时间不能替代当事人获知时间。12月2日直真科技13:15缺一根，未填补，此后不估累计均价。表中名称链接至新浪滚动行情，固定样本保存在同目录“五分钟”内。']
 (base/'近月倒读.md').write_text('\n\n'.join(doc)+'\n',encoding='utf8')
 save('分时核对.tsv',raw)
 print('精读篇数、段数、五分钟线',len(keys),sum(len(x['parts']) for x in notes.values()),len(raw)-1)
