from pathlib import Path
import json,sys,os,re,sqlite3,zipfile,io,urllib.request as u,hashlib
from PIL import Image,ImageDraw
os.chdir(Path(__file__).resolve().parents[1])
def dump(name,obj):Path(name).write_text(json.dumps(obj,ensure_ascii=False,indent=1),encoding='utf-8')
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[4]/'源码'/'src'))
import project_settings as cfg
from assets import read_media
db=sqlite3.connect(cfg.local("database").as_uri()+"?mode=ro",uri=True)
db.row_factory=sqlite3.Row
q=db.execute
D={}
for r in q("select * from posts where day between '2026-01-01' and '2026-12-18' order by day"):
 a={k:r[k] for k in 'day clock title id url state'.split()}
 a['body']=json.loads(r['body'])
 a['c']=[dict(row) for row in q('select seq,parent_seq p,author a,text t,shown s,timestamp ts,images from comments where post_id=? order by seq',(a['id'],))]
 d=a['day'][5:].replace('-','')
 if a['id']=='2247490392-1' and q('select nick from comments where post_id=? and seq=11',(a['id'],)).fetchone()[0]=='老王归来':
  a['c'][10]['a']=0
 D[d]=a
 if r['media_zip']:
  z=zipfile.ZipFile(io.BytesIO(read_media(db,r['id'],r['media_zip'])))
  for i,n in enumerate(sorted(z.namelist())):
   dst=Path('底稿/看图/'+d+'_'+str(i+1)+'.jpg')
   if not dst.exists():
    im=Image.open(io.BytesIO(z.read(n))).convert('RGB')
    im.thumbnail((1200,1800))
    im.save(dst,quality=90,subsampling=0)
dump('底稿/posts.json',D)
for code in ['sh000001','sz399006','sz399001']:
 f=Path('底稿/'+code+'.json')
 if not f.exists():
  url='https://web.ifzq.gtimg.cn/appstock/app/fqkline/get?param='+code+',day,2025-12-15,2026-12-18,320,qfq'
  data=json.load(u.urlopen(url,timeout=20))['data'][code]
  dump(f,{'url':url,'data':data.get('day') or data['qfqday']})
days=[x[0] for x in json.loads(Path('底稿/sh000001.json').read_text(encoding='utf8'))['data'] if x[0]>='2025-12-30']
dump('底稿/days.json',days)
print('days',len(days),days[-1],'missing',set(days[2:])-set(a['day'] for a in D.values()),'off',set(a['day'] for a in D.values())-set(days))
print('sha',hashlib.sha256(cfg.local('database').read_bytes()).hexdigest())
print(len(D),len(list(Path('底稿/看图').glob('*.jpg'))))
