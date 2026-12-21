import re,json,os,urllib.request as u,datetime as dt,time,sys
from pathlib import Path
os.chdir(Path(__file__).resolve().parent)
def get(n):return json.loads(Path(n).read_text(encoding='utf8'))
def write(n,x):Path(n).write_text(json.dumps(x,ensure_ascii=False,separators=(',',':')), encoding='utf8')
P=get('../底稿/股价.json')
D=get('../底稿/posts.json')
codes=get('../底稿/股票对照.json')
stocks={n:P[n]['code'] for n in P if any(n in l.split('|')[2] for m in ['11','12'] for l in Path('../底稿/'+m+'.txt').read_text(encoding='utf8').splitlines() if l[:4]>='1118' and '|' in l)}
for n in ('电科芯片 电科网安 九安医疗 中广核技 兰石重装 浙大网新 航锦科技 二六三 国光电器 中兴商业 康力源 西安饮食 常山北明 华胜天成 东信和平 峨眉山A 华东重机 荣联科技 直真科技 中贝通信 神州信息 格尔软件 华映科技 华立股份 深圳华强 四川长虹 中电鑫龙 捷昌驱动 国盾量子 中船特气 金牛化工 神州数码 先导基电 光迅科技 润和软件 拓维信息 中嘉博创 天圣制药 九阳股份 旋极信息 艾融软件 中京电子 金新农 新易盛 东山精密 克来机电 真视通 盛剑科技 长虹美菱 文投控股 海光信息 中芯国际 中际旭创 东方海洋 张江高科 中央商场 慧博云通').split():
 c=codes.get(n,'')
 if n in P:stocks[n]=P[n]['code']
 elif c:stocks[n]=('sh' if c[0]=='6' else 'sz')+c
 else:print('missing',n)
stocks.update({'沪指':'sh000001','创业板':'sz399006','科创50':'sh000688','芯片ETF':'sz159995','通信ETF':'sh515880','科技ETF':'sh515000','软件ETF':'sz159852','机器人ETF':'sz159770','消费ETF':'sz159928'})
def fetch(n,c):
 f=Path('五分钟/'+n+'.json')
 if f.exists():return
 url=f'https://quotes.sina.cn/cn/api/jsonp_v2.php/var%20_{c}=/CN_MarketDataService.getKLineData?symbol={c}&scale=5&ma=no&datalen=1200'
 t=u.urlopen(url,timeout=10).read().decode()
 rows=json.loads(t[t.index('['):t.rindex(']')+1])
 assert rows[-1]['day'].startswith('2026-12-18')
 write(f,dict(n=n,code=c,url=url,rows=rows))
if __name__=='__main__':
 for n,c in stocks.items():
  try:fetch(n,c)
  except Exception as e:print(n,e)
  time.sleep(.23)
 print(len(stocks),len(list(Path('五分钟').glob('*.json'))))
