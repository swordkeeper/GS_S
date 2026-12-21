import sys,os,json,math
from pathlib import Path
from PIL import Image,ImageDraw,ImageFont
os.chdir(Path(__file__).resolve().parents[1])
D=json.loads(Path('底稿/posts.json').read_text(encoding='utf8'))
m=sys.argv[1]
st=sys.argv[2] if len(sys.argv)>2 else ''
L=[]
def fmt(t):return str(t or '').strip().replace('\n',' ')
for d,a in D.items():
 if not d.startswith(m) or (st and d not in st):continue
 L+=sorted(Path('底稿/看图').glob(d+'*.jpg'))
 print(d,a['clock'],a['title'],''.join(b.get('text','▪') for b in a['body']))
 c=a['c']
 for i,r in enumerate(c):
  if r['a']:
   t=c[r['p']-1] if r['p'] else None
   print(str(r['seq'])+(' '+fmt(t['t'])[:13] if t and not t['a'] and len(r['t'])<=24 else '')+'→'+fmt(r['t']),end=' ' if i<len(c)-1 else '')
 print()
if not L:print('本次没有配图');sys.exit(0)
w,h,n=324,117,4
out=Image.new('RGB',(w*n,h*math.ceil(len(L)/n)),(50,50,50))
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[2]/'源码'/'src'))
import project_settings as cfg
font=ImageFont.truetype(cfg.font(),14)
for i,path in enumerate(L):
 im=Image.open(path)
 x,y=(i%n)*w,(i//n)*h
 out.paste(im.crop((0,0,210,21)),(x,y))
 ImageDraw.Draw(out).text((x+224,y+1),path.stem,'white',font=font)
 if im.height>im.width:im=im.crop((0,0,im.width,min(im.width,im.height)))
 im=im.crop((0,0,im.width,im.height))
 im=im.resize((w-2,h-23))
 out.paste(im,(x,y+21))
out.save('底稿/tmp.jpg',quality=95,subsampling=0)
