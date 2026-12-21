from pathlib import Path
import re,datetime as dt,json,urllib.request as u,time,sys,os
os.chdir(Path(__file__).resolve().parents[1])
def get(file,default=None):
 return json.loads(Path(file).read_text(encoding='utf8')) if Path(file).exists() else default
days=get('底稿/days.json')
M=get('底稿/cls.json',{})
def snapshot():
 Path('底稿/cls.json').write_text(json.dumps(M,ensure_ascii=False,indent=1),encoding='utf8')
def update():
 ids=list(dict.fromkeys([i for p in sorted(Path('底稿').glob('cls*.txt')) for i in re.findall(r'\b2\d{6}\b',p.read_text(encoding='utf-8'))]))
 for i in ids:
  if i in M:continue
  url='https://www.cls.cn/detail/'+i
  try:
   t=u.urlopen(url,timeout=8).read().decode()
   s=json.loads(re.search(r'<script id="__NEXT_DATA__".*?>(.+?)</script>',t).group(1))['props']['pageProps']['articleDetail']
   timecn=dt.datetime.fromtimestamp(s['ctime'],dt.timezone(dt.timedelta(hours=8))).strftime('%Y-%m-%d %H:%M')
   title=s['title']
   line=re.sub('<.*?>','',s['content'])[:530]
   def num(pattern):
    match=re.search(pattern,line)
    if match:return match[1]
   M[i]=dict(url=url,day=timecn[:10],t=timecn[11:],title=title,up=num(r'(\d+)股涨停'),fail=num(r'(\d+)股炸板'),rate=num(r'封板率[为达约]?([\d.]+)%'),amt=num(r'成交(?:额|金额|量)(?:为|约|达|约为)?([\d.]+[万亿兆]+)'),leaders=(num(r'封板率.{0,7}%[。，](.{3,100}?)。') or '')[:55] if '焦点复盘' in title else '')
   snapshot()
  except Exception as e:print(i,str(e),flush=True)
  time.sleep(.36)
missing=lambda: [d for d in days if not any(x['day']==d and '焦点复盘' in x['title'] for x in M.values())]
if __name__=='__main__':
 for n in range(int(sys.argv[1]) if len(sys.argv)>1 else 1):
  update()
  if n+1<(int(sys.argv[1]) if len(sys.argv)>1 else 1):time.sleep(18)
 print(len(M),len(missing()),missing()[:20])
