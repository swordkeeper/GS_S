import json,subprocess,re,concurrent.futures as cf
from pathlib import Path
codes={r.split('\t')[0]:re.findall('symbol=(.*?)&',r)[0] for r in Path('../../盘前推演/20261221/周五对照.tsv').read_text(encoding='utf-8-sig').splitlines()[1:]}
codes.update({r.split('\t')[0]:r.split('\t')[1] for r in Path('../1218/行情来源.tsv').read_text(encoding='utf-8-sig').splitlines()[1:] if r.split('\t')[0] in '首开股份 机器人ETF 软件ETF 沪指 九安医疗 国盾量子 每日互动 拓维信息 中国长城'})
codes.update(招商南油='sh601975',中远海能='sh600026',通源石油='sz300164',昆仑万维='sz300418',蓝色光标='sz300058')
def get(n):
 c=codes[n];f=Path(n+'.json')
 if not f.exists():
  u=f'https://quotes.sina.cn/cn/api/jsonp_v2.php/var%20_{c}=/CN_MarketDataService.getKLineData?symbol={c}&scale=1&ma=no&datalen=320'
  s=subprocess.check_output(['curl.exe','-s','--retry','2','--max-time','12',u]).decode()
  f.write_text(json.dumps(dict(url=u,data=json.loads(s[s.index('['):s.rindex(']')+1]))))
 a=json.loads(f.read_text())['data'];b=float([r for r in a if '12-18' in r['day']][-1]['close']);m=[r for r in a if '12-21' in r['day'] and r['day'][11:16]<='10:15']
 pct=lambda v:round(100*(float(v)/b-1),2)
 return [n,c,b,m[0]['open'],pct(m[0]['open'])]+[pct(m[i]['close']) for i in (0,2,4,9,14,29,44)]+[round(sum(float(r['amount']) for r in q)/1e8,2) for q in (m[:5],m[5:15],m[15:])]+[m[-1]['close']]
with cf.ThreadPoolExecutor(6) as pool,open('对照.tsv','w',encoding='utf-8-sig') as o:
 print('股票 代码 昨收 开盘 开% 31 33 35 40 45 10点 1015 前5亿 后10亿 后30亿 1015价'.replace(' ','\t'),file=o)
 for t in [pool.submit(get,n) for n in codes]:
  try:
   r=t.result();print(*r,sep='\t',file=o);print(r[0],*r[4:7],*r[9:13])
  except Exception as e:print(e)
