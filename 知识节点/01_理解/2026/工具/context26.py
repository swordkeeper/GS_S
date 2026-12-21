from build import *
def context():
 def volume(x):
  amt=x.get('amt')
  if not amt:return -1.
  assert re.fullmatch(r'[1-4](\.\d+)?万亿',amt)
  return float(amt[:-2])
 def leader(x):
  lead=x.get('leaders') or ''
  line=lead.split('，')[0]
  if not line:return ''
  a=re.fullmatch(r'(.+?)((?:20cm *)?\d+(?:天\d+|连)板)',line)
  assert a,line
  return '、'.join(a[1].split('、')[:2])+' '+a[2]
 for i,d in enumerate(days):
  x=M[d];x['example']=leader(x)
  x['series']=[M[y]['up'] for y in days[max(0,i-4):i+1]]
 table('每日市场',[['交易日','涨停','炸板','复算封板率%','报道封板率%','差逾1.1百分点','来源标题','来源链接']+[n+z for n in ('上证','创业板','深成') for z in ('开盘','收盘','开盘%','收盘%')]+['报道成交额','强股举例','截至当日近五日涨停家数']]+[info(M[k])+sum(M[k]['idx'],[])+[M[k].get('amt'),M[k]['example'],' → '.join(map(str,M[k]['series']))] for k in days])
 out=[['前一市场日','有帖交易日','含买加日','比例%','仅当篇含买加日','仅当篇比例%']+g[0][1:]]
 for title,fn in [('涨停少于50',lambda x:x['up']<50),('涨停50至99',lambda x:50<=x['up']<100),('涨停至少100',lambda x:x['up']>=100),('复算封板率不足70%',lambda x:x['calc']<70),('复算封板率70至不足80%',lambda x:70<=x['calc']<80),('复算封板率至少80%',lambda x:x['calc']>=80),('成交额不足2万亿',lambda x:0<=volume(x)<2),('成交额2至不足2.5万亿',lambda x:2<=volume(x)<2.5),('成交额2.5至不足3万亿',lambda x:2.5<=volume(x)<3),('成交额至少3万亿',lambda x:volume(x)>=3),('成交额缺',lambda x:volume(x)<0)]:
  dates={a['day'] for a in A if a['day'] in M and fn(M[a['pre']])}
  ev=[r for r in tr if r['day'] in dates]
  n=len(dates);m=len(set(r['day'] for r in ev));c=len(set(r['day'] for r in ev if r['k']=='+'))
  out.append([title,n,m,round(100*m/n,2),c,round(100*c/n,2)]+stat(title,ev)[1:])
 for b,e in [(1,4),(4,7),(7,12)]:
  assert [sum(r[i] for r in out[b:e]) for i in (1,2,6)]==[232,138,166]
 table('择时与出手频率',out)
 print('有市场成交额、强股、标注封板差异',sum(bool(x.get('amt')) for x in M.values()),sum(bool(x['example']) for x in M.values()),sum(bool(x['warn']) for x in M.values()))
if __name__=='__main__':context()
