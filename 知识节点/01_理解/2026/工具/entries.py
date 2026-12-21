from build import *
def enrich():
 L=[]
 history={x['key']:x for x in A}
 follow=[]
 for l in Path('底稿/交易线索.txt').read_text(encoding='utf8').splitlines():
  if not l:continue
  d,n,how,why,k=l.split()
  match=[r for r in tr if r['d']==d and r['n'].startswith(n)]
  assert len(match)==1,l
  r=match[0];name=r['n']
  assert (d,name) not in L and (k=='-' or k in history and k>d)
  L.append((d,name));a=history[d]
  after='后续未定位' if k=='-' else '后续提及'
  if k!='-':
   t=next((s for s in history[k]['stocks'] if s['n']==name),None)
   if t and t['k'] in '-T=':after=t['a']+'线索'
   history[k].setdefault('back',[]).append([d,name])
  a.setdefault('entry',[]).append([name,how,why,k,after])
  follow.append([a['day'],name,r['code'],r['a'],how,why,history[k]['day'] if k!='-' else None,after,r.get('prev5'),r['gap'],r['change'],r['hit'],r['closed'],r['no'],r['nc'],a['id'],r['url'],howgroup(how)])
 assert len(tr)==len(L)
 table('买入与后续线索',[['对应日期','证券','代码','证据时间','介入描述','当时依据或研究推断','后续帖子日期（未必是退出日）','该帖标记','此前5日涨跌%','当日开盘%','当日收盘%','日高触参考价','收于参考价','次日开盘%','次日收盘%','文章编号','行情地址','介入归组']]+follow)
 print('线索',len(L),Counter(y[7] for y in follow))
 return follow
def howgroup(h):
 for label,pat in [('回封','回封'),('顶或排','顶|排入|排板'),('半路或追涨','半路|正七追'),('扫入','扫'),('竞价或开盘','竞价|^开盘$'),('低吸','低吸'),('板上或打板','板上|打板|一封')]:
  if re.search(pat,h):return label
 return '其他或细节不足'

def crosscheck(f):
 by=collections.defaultdict(list)
 for u in f:
  by[howgroup(u[4])].append(next(r for r in tr if r['day']==u[0] and r['n']==u[1]))
 descriptions={
 '掌阅科技':'节前排内容审核。节后首日原帖已持有，图示分卖，节前委托能否直接对应卖出量仍存疑。',
 '汉缆股份':'同在节前排队。节后按电力防守处理，炸板卖半，25日继续卖。',
 '新锦动力':'节后油气启动当天排队。次日卖图支持已经拿到仓位。',
 '招商轮船':'磷化工之外另排油运。次日谈到运价和分时仍持有。',
 '通光线缆':'排光纤和电力交集的回封。次日说卖一半昨天买的电，以卖图对照。',
 '科创新材':'只说排北交所回封，看不到单子。次文晒出科创卖点并反思小仓大亏。',
 '长江证券':'券商晋级时下单。次帖写明被华安抢先，等到翻绿才出。',
 '威士顿':'只给上海、算力、应用、机器人和20厘米线索。次文点名威士顿，称小亏离开。'}
 ext=[];o=[]
 for i,a in enumerate(A[:-1]):
  b=A[i+1]
  for y in a['stocks']:
   if y['k']!='?':continue
   other=next((t for t in b['stocks'] if t['n']==y['n'] and t['k'] in '-='),None)
   if not other:continue
   n=y['n'];w=descriptions[n];assert y['next']==b['day']
   ext.append(y)
   a.setdefault('extra',[]).append([n,b['key'],w])
   o.append([a['day'],n,b['day'],other['a'],w,y['closed'],y['no'],y['nc'],a['link'],b['link'],y['url']])
 assert len(ext)==8
 table('跨帖持仓核对',[['原委托日','标的','次日帖','次文明确动作','推断及依据（单列）','委托日收参考价','次开%','次收%','当篇','后篇','日线']]+o)
 stats=[g[0]]
 for k,rs in by.items():
  stats.extend([stat(k,rs),stat(k+'（限当篇）',[r for r in rs if r['k']=='+'])])
 stats.extend([stat('跨帖持仓另列',ext),stat('主样本与跨帖持仓合并',tr+ext)])
 table('按买入描述分组',stats)
 for r in stats[1:]: print(*r)
