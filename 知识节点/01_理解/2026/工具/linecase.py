"""Construct the 12/18 close reading from immutable local snapshots."""
import json,re,csv
from decimal import Decimal,ROUND_HALF_UP,ROUND_DOWN
from pathlib import Path
from collections import Counter
base=Path('逐句研究/1218')
def save(n,rows):
 with (base/(n+'.tsv')).open('w',encoding='utf-8-sig',newline='') as f:
  csv.writer(f,delimiter='\t').writerows(rows)
def height(A,P):
 records=[['文章日期','标的','当日触板','前连续收板','当日尝试第几板','收板','可比历史天数(最多10)','过去十日收板距今交易日','窗口内有过连续封板','日线']]
 for x in A:
  for s in x['stocks']:
   if s['k'] not in ('+','补') or not s.get('q'):continue
   n=s['n'];data=P[n]['data'];keys=sorted(data);i=keys.index(x['day']);lim=s['lvl']
   past=[]
   for j in range(1,min(i,11)):
    target=(Decimal(data[keys[i-j-1]][1])*(100+lim)/100).quantize(Decimal('.01'),rounding=ROUND_DOWN if lim==30 else ROUND_HALF_UP)
    if target==Decimal(data[keys[i-j]][1]):past.append(j)
   prev=0
   while prev+1 in past:prev+=1
   records.append([x['day'],n,int(s['hit']),prev,prev+1 if s['hit'] else 0,int(s['closed']),min(i-1,10),' '.join(map(str,past)),int(any(j+1 in past for j in past)),s['url']])
 assert len(records)==167
 for t in ['2026-01-01','2026-11-18']:
  rr=[r for r in records[1:] if r[0]>=t];first=[r for r in rr if r[4]==1]
  print(t,Counter(r[4] for r in rr),'近十日封板、连板',sum(bool(r[7]) for r in first),sum(r[8] for r in first))
 save('全年板位',records)
def enrich_linecase(A,P):
 height(A,P)
 z=next(a for a in A if a['key']=='1218')['deep']
 src=[['名称','代码','来源','滚动数据链接','原始文件']]
 minute=[['名称','日期时间','相对发帖','昨收','开','高','低','收','涨跌幅%','量','额','当日估算均价']]
 seq={}
 for p in sorted(base.glob('*.json')):
  n=p.stem
  data=json.loads(p.read_text('utf8'))
  src.append([n,data['code'],'新浪一分钟',data['url'],p.name])
  prev=None;day=None;seq[n]=[]
  for r in data['rows']:
   d=r['day'][:10];tm=r['day'][11:16]
   if d!=day:
    day=d;y=prev;amt=vol=0
   prev=float(r['close'])
   if d<'2026-12-14':continue
   assert y and d<='2026-12-18'
   amt+=float(r['amount']);vol+=int(r['volume'])
   ch=round(100*(prev/y-1),4)
   vw=round(amt/vol,4) if vol and n not in ('沪指','创业板','科创50','深证成指') else None
   a=[float(r[k]) for k in ('open','high','low','close')]
   minute.append([n,r['day'],'帖前' if d<'2026-12-18' or tm<'10:21' else '同分钟或其后',y,*a,ch,r['volume'],r['amount'],vw])
   if d=='2026-12-18' and tm<'10:21':
    if not seq[n]:seq[n].append([a[0],round(100*(a[0]/y-1),4),None,None,None])
    assert tm==f'{(570+len(seq[n]))//60:02}:{(570+len(seq[n]))%60:02}'
    seq[n].append([prev,ch,a[1],a[2],vw])
  assert len(seq[n])==51
 save('分钟证据',minute)
 qrows=[['名称','开盘价','17日全天元','18日开盘元','占昨全天%','至09:31累计元','占昨全天%','开盘后新增元','来源']]
 for p in sorted((base/'开盘核验').glob('*.json')):
  n=p.stem;data=json.loads(p.read_text('utf8'))
  src.append([n,'','腾讯累计',data['url'],'开盘核验/'+p.name])
  cur,last=data['rows'][:2]
  assert (cur['date'],last['date'])==('20261218','20261217')
  rows=cur['data']
  assert rows[0][:4]=='0930' and rows[1][:4]=='0931'
  o=float(rows[0].split()[1]);assert o==seq[n][0][0]
  start,first,prior=[float(t.split()[-1]) for t in (rows[0],rows[1],last['data'][-1])]
  qrows.append([n,o,prior,start,round(100*start/prior,3),first,round(100*first/prior,3),round(first-start,2),data['url']])
 save('开盘核对',qrows);save('行情来源',src)
 text=(base/'逐句复盘.md').read_text('utf8')
 chapters=[];intro=[]
 for p in text.split('\n\n'):
  p=p.strip()
  if p.startswith('## '):chapters.append([p[3:],[]])
  elif p and not p.startswith(('# ','2026 年 12 月 18 日，星期五','[16日原帖]')):
   (chapters[-1][1] if chapters else intro).append(p)
 assert len(chapters)==14
 z['linecase']=dict(intro=intro,chapters=chapters,prices=seq)
 print('逐句复核',len(text),'字符',len(minute)-1,'根',len(seq),'个观察对象')

