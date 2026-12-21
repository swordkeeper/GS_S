from market import *
out={}
for i,s in M.items():
 if '焦点复盘' in s['title'] or re.search(r'日涨停分析',s['title']) and s['day'] in missing():
  x=s.copy()
  if not x['fail']:
   t=u.urlopen(x['url'],timeout=10).read().decode()
   a=json.loads(re.search(r'<script id="__NEXT_DATA__".*?>(.+?)</script>',t).group(1))['props']['pageProps']['articleDetail']
   line=re.sub('<.*?>','',a['content'])
   x['fail']=re.search(r'(\d+)股?(?:封板未遂|炸板)',line)[1]
   time.sleep(.4)
  out[x['day']]=x
for md,n,k,link in [('02-10',60,8,'https://finance.sina.com.cn/roll/2026-02-10/doc-inhminum5562688.shtml'),('03-10',56,22,'https://finance.sina.com.cn/jjxw/2026-03-10/doc-inhqpaer6209220.shtml')]:
 d='2026-'+md
 out[d]=dict(day=d,title='财联社焦点复盘（新浪转载）',url=link,up=n,fail=k,t='盘后',rate=round(100*n/(n+k)))
assert set(out)==set(days)
for d,x in out.items():
 for k in ['up','fail']:x[k]=int(x[k])
 x['calc']=round(x['up']*100/(x['up']+x['fail']),1)
 x['warn']=abs(100*x['up']/(x['up']+x['fail'])-float(x['rate']))>1.1
Path('底稿/复盘.json').write_text(json.dumps(out,ensure_ascii=False,indent=1),encoding='utf8')
print(len(out))
