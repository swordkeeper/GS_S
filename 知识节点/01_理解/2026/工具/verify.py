from build import *
def get_sell():
 o=[]
 for a in A:
  for x in a['stocks']:
   if x['k']!='-' or not x.get('q'):continue
   day=a['day'];idx=days.index(day);z=P[x['n']]['data'];r=days[idx:idx+4]
   c=x['q'][1]
   cs=[float(z[u][1]) if u in z else None for u in r]
   if len(cs)!=4 or not all(cs):continue
   o.append([a['key'],x['n'],c,cs[1],cs[3],percent(cs[1],c),percent(cs[3],c),x['url']])
 table('卖减后的价格',[['文章日MMDD','标的','当日收','次日收','第三日收','次日相对%','第三日相对%','日线']]+o)
 for m in ['全年','01','02','03','04','05','06','07','08','09','10','11','12']:
  v=[r for r in o if m=='全年' or r[0].startswith(m)]
  print(m,len(v),sum(r[5]>0 for r in v),round(median(r[5] for r in v),2),sum(r[6]>0 for r in v),round(median(r[6] for r in v),2))
 print([(r[0],r[1],r[6]) for r in o if r[6]<-25 or r[6]>33.4])
 return o
def checks():
 assert len(M)==235 and len(A)==238 and len(ans)==798
 assert sum(len(a['cs']) for a in A)==3234
 assert all(t['seq']==i+1 for a in A for i,t in enumerate(a['cs']))
 assert sum(a['day'] in M for a in A)==232
 assert all(a['day'] in M for a in A if any(t['k'] in '+补' for t in a['stocks']))
 assert len(tr)==166 and sum(r['closed'] for r in tr)==134 and sum(r['hit'] for r in tr)==160
 assert all(y['code'] or y['n'].endswith(('债','H','ETF')) for x in A for y in x['stocks'])
 assert all(x['n'] in P for x in tr)
 assert all(x['y'] and x['prev']<x['day'] for x in tr)
 for x in A:
  for i in re.findall(r'#(\d+)',x['note']):
   assert x['cs'][int(i)-1]['a'] or (x['key'],i)==('1121','6')
 print('OK',len(tr),len(P),len(rr),'对照',sum(y['k']=='参' for a in A for y in a['stocks']))
if __name__=='__main__':checks();get_sell()
