from market import *
def save(p,d):Path(p).write_text(json.dumps(d,ensure_ascii=False),encoding='utf8')
def stocks():
 f='底稿/股票对照.json'
 if not Path(f).exists():
  raw=json.load(u.urlopen('https://www.cninfo.com.cn/new/data/szse_stock.json'))['stockList']
  save(f,{r['zwjc'].replace(' ',''):r['code'] for r in raw})
 s=get(f)
 for name,code in list(s.items()):s.setdefault(re.sub(r'^([*]?ST|XD|XR|DR)','',name),code)
 s.update(get('底稿/别名.json',{}))
 return s
def read():
 a={}
 for p in sorted(Path("底稿").glob('[01][0-9].txt')):
  for l in p.read_text(encoding='utf-8').splitlines():
   if not l:continue
   d,t,s,b=l.split('|')
   assert d not in a and len(d)==4
   a[d]=dict(tag=t,stocks=s.split(),note=b)
 for line in Path('底稿/参照.txt').read_text(encoding='utf8').splitlines():
  if not line:continue
  d,*names=line.split()
  for n in names:
   if n not in [t[1:] for t in a[d]['stocks']]:a[d]['stocks'].append('参'+n)
 return a
def prices():
 P=get('底稿/股价.json',{})
 S=stocks()
 N=sorted(set(t[1:] for r in read().values() for t in r['stocks']))
 print('names',len(N),'codes',len(S),'unresolved',[n for n in N if n not in S])
 for n in N:
  if n not in S or P.get(n,{}).get('data'):continue
  sym=('sh' if S[n][0]=='6' else 'sz' if S[n][0] in '03' else 'bj')+S[n]
  url=f'https://quotes.sina.cn/cn/api/jsonp_v2.php/var%20_{sym}=/CN_MarketDataService.getKLineData?symbol={sym}&scale=240&ma=no&datalen=300'
  try:
   t=u.urlopen(url,timeout=10).read().decode()
   data=json.loads(t[t.index('['):t.rindex(']')+1])
   assert data and data[-1]['day']>='2026-12-01'
   P[n]=dict(code=sym,url=url,name=n,data={r['day']:[r[k] for k in ['open','close','high','low','volume']] for r in data if r['day']>='2025-12-15'})
   save('底稿/股价.json',P)
  except Exception as e:print(n,str(e))
  time.sleep(.68)
if __name__=='__main__':prices()
