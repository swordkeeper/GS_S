from prices import *
import html,statistics,csv,io,math,collections,zipfile,hashlib
from decimal import Decimal, ROUND_HALF_UP, ROUND_DOWN
from statistics import median,mean
from collections import Counter
D=get('底稿/posts.json');R=read();P=get('底稿/股价.json')
assert set(R)==set(D) and len(R)==238
M=get('底稿/复盘.json')
K=[get('底稿/'+c+'.json') for c in ['sh000001','sz399006','sz399001']]
assert all(d in M for d in days)
act={'+':'买加','补':'后证买入','-':'卖减','=':'持有','T':'双向','?':'待证或观察','参':'对照'}
def percent(a,y):return round((float(a)/float(y)-1)*100,3) if y and a else None
def savejson(dest,v):Path(dest).write_text(json.dumps(v,ensure_ascii=False,separators=(',',':')),encoding='utf8')
def table(dest,rows):
 s=io.StringIO();c=csv.writer(s,lineterminator='\n',delimiter='\t');c.writerows(rows);Path('数据/'+dest+'.tsv').write_text(s.getvalue(),encoding='utf-8-sig')
def info(x):
 y=x.get('day');return [y,x['up'],x['fail'],x['calc'],x['rate'],x['warn'],x['title'],x['url']]
for i,b in enumerate(K):
 for j,v in enumerate(b['data']):
  if v[0] in M:
   y=b['data'][j-1][2];o,c,h,l=map(float,v[1:5])
   M[v[0]].setdefault('idx',[]).append([round(o,2),round(c,2),percent(o,y),percent(c,y)])
for x in M.values():assert len(x['idx'])==3
table('每日市场',[['交易日','涨停','炸板','复算封板率%','报道封板率%','差逾1.1百分点','来源标题','来源链接']+[n+z for n in ('上证','创业板','深成') for z in ('开盘','收盘','开盘%','收盘%')]]+[info(M[k])+sum(M[k]['idx'],[]) for k in days])
calendar=[v[0] for v in K[0]["data"]]
A=[];tr=[];rr=[];ans=[];months=collections.defaultdict(list)
for d,b in D.items():
 day=b['day'];p=R[d];curr=M.get(day);pre=M[max(k for k in days if k<day)]
 j=days.index(day) if curr else None
 s=[];a=dict(key=d,day=day,title=b['title'],clock=b['clock'],link=b['url'],id=b['id'],tag=p['tag'],note=p['note'],body=b['body'],cs=b['c'],stocks=s,pre=pre['day'],state=b['state'])
 for y in b['c']:
  if y['a']:ans.append([day,b['title'],y['seq'],y['s'],y['p'],b['c'][y['p']-1]['t'] if y['p'] else '',y['t']])
 for tok in p['stocks']:
  n=tok[1:];co=tok[0];action=act[co];src=P.get(n,{});z=src.get('data',{});sym=src.get('code','')
  row=dict(n=n,a=action,k=co,code=sym,url=src.get('url',''))
  if day in z:
   last=max((k for k in z if k<day),default=None);prev=z[last][1] if last else None
   o,c,h,l=map(float,z[day][:4])
   nd=days[j+1] if j+1<len(days) else None
   v=z.get(nd,[None]*4)
   lim=30 if sym.startswith('bj') else 20 if sym.startswith(('sz30','sh68')) else 10
   target=float((Decimal(prev)*Decimal(100+lim)/100).quantize(Decimal('.01'),rounding=ROUND_DOWN if lim==30 else ROUND_HALF_UP)) if prev else None
   hit=h==target;close=c==target
   ix=calendar.index(day)
   dates=calendar[ix-6:ix]
   if len(dates)==6 and all(t in z for t in dates):
    past=[float(z[t][1]) for t in dates]
    if all(abs(percent(b,a))<lim+.45 for a,b in zip(past,past[1:])):
     row.update(prev5=percent(past[-1],past[0]),trail=past)
   row.update(q=[o,c,h,l],y=float(prev) if prev else None,prev=last,gap=percent(o,prev),change=percent(c,prev),next=nd,no=percent(v[0],c),nc=percent(v[1],c),nh=percent(v[2],c),nl=percent(v[3],c),hit=hit,closed=close,lvl=lim)
   if co in '+补':
    tr.append(dict(d=d,day=day,pre=pre['calc'],up=pre['up'],**row))
  s.append(row)
  rr.append([day,b['clock'],b['title'],action,n,sym,row.get('prev'),row.get('y'),*row.get('q',[None]*4),*[row.get(t) for t in ['gap','change','lvl','hit','closed','next','no','nc','nh','nl']],pre['up'],pre['calc'],row.get('prev5'),row['url']])
 A.append(a);months[d[:2]].append(a)
table('逐股核对',[['日期','时间','文章','标记','标的','代码','前一有价日','前收','今开','今收','最高','最低','今开%','今收%','核对幅度%','最高触及参考价','收于参考价','下一市场日','次开%','次收%','次高%','次低%','昨日全市场涨停','昨日复算封板率%','此前5日涨跌%','原行情链接']]+rr)
table('作者答问',[['文章日期','标题','序号','原显示时间','父序号','对应上文（只用结构关联）','作者文字']]+ans)
table('逐篇索引',[['文章日期','时间','标题','情境','标的标记','研究判断','留言总数','作者条数','文章ID','原帖']]+[[x['day'],x['clock'],x['title'],x['tag'],'、'.join(y['a']+y['n'] for y in x['stocks']),x['note'],len(x['cs']),sum(y['a'] for y in x['cs']),x['id'],x['link']] for x in A])
def stat(group,z):
 v=[r for r in z if r['no'] is not None]
 return [group,len(z),sum(r['hit'] for r in z),sum(r['closed'] for r in z),len(v),sum(r['no']>0 for r in v),*[round(median(r[t] for r in v),2) for t in ['no','nc','nh','nl']]]
g=[['组别','条数','触参考价','收参考价','有次日','高开数','次开中位%','次收中位%','次高中位%','次低中位%']]
for name,fn in [('所有',lambda r:1),('当篇',lambda r:r['k']=='+'),('后证',lambda r:r['k']=='补'),('收于参考价',lambda r:r['closed']),('触及但没收住',lambda r:r['hit'] and not r['closed']),('未触及',lambda r:not r['hit']),('昨涨停少于50',lambda r:r['up']<50),('昨涨停50至99',lambda r:50<=r['up']<100),('昨涨停至少100',lambda r:r['up']>=100),('昨封板率低于70',lambda r:r['pre']<70),('昨封板率70至80以下',lambda r:70<=r['pre']<80),('昨封板率至少80',lambda r:r['pre']>=80)]:
 z=[r for r in tr if fn(r)];g.append(stat(name,z))
for m in months:
 z=[r for r in tr if r['d'][:2]==m];g.append(stat(m+'月',z))
for lim in [10,20,30]:g.append(stat(str(lim)+'%参考',[r for r in tr if r['lvl']==lim]))
for label,low,hi in [('前五日下跌',-999,0),('前五日0至10以下',0,10),('前五日10至25以下',10,25),('前五日至少25',25,999)]:
 g.append(stat(label,[r for r in tr if r.get('prev5')!=None and low<=r['prev5']<hi]))
for label,fn in [('当篇且收住',lambda r:r['closed']),('当篇触及没收住',lambda r:r['hit'] and not r['closed'])]:
 g.append(stat(label,[r for r in tr if r['k']=='+' and fn(r)]))
table('买入环境统计',g)
savejson('底稿/事件.json',tr)
if __name__=='__main__':
 print('文章、留言、作者、标的、出手日、动作、无次日',len(A),sum(len(x['cs']) for x in A),len(ans),len(P),len({r['d'] for r in tr}),Counter(y['k'] for x in A for y in x['stocks']),[(r['d'],r['n']) for r in tr if r['no'] is None])
 for r in g:print(*r)
 print('未触',[(r['d'],r['n']) for r in tr if not r['hit']])
 print('最大涨跌',[(r['d'],r['n'],r['no']) for r in tr if abs(r['no'] or 0)>r['lvl']+.35])
