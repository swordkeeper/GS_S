"""从研究稿生成手机竖版 PDF。依赖 reportlab。参数为项目内 .md 路径。
语法见 20261222 示例。# 日期 | 期名；## 栏目 | 标题；### 小标题；
> 重点；! 提醒；~ 小注；| 表格；@ 来源提示；[短名](网址) 页脚链接。
![图名](相对路径.png) 可插入研究稿旁或项目内的本地分时图。
"""
import os, re, sys, io
from pathlib import Path
from reportlab.pdfgen.canvas import Canvas
from reportlab.pdfbase import pdfmetrics as fm
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.lib.colors import HexColor
from reportlab.lib.utils import ImageReader
sys.path.insert(0,str(Path(__file__).resolve().parent/'src'))
from project_settings import ROOT,config,local,report_pdf

W,H,X=458,822,26
B=W-2*X
ink,green,navy,orange='#152F3C','#086E64','#0F3943','#A04420'
grey,pale='#49616B','#E6F2EE'
def fonts():
    win=Path(os.environ['WINDIR'])/'Fonts' if os.name=='nt' else None
    # A project-provided font takes precedence over platform defaults.
    pairs=[]
    if config().get('font'): pairs.append((local('font'),local('font')))
    if win:pairs.append((win/'msyh.ttc',win/'msyhbd.ttc'))
    pairs.extend([(Path('/System/Library/Fonts/PingFang.ttc'),)*2,
                  (Path('/usr/share/fonts/truetype/wqy/wqy-zenhei.ttc'),)*2])
    for r,b in pairs:
        if not r.is_file():continue
        try:
            fm.registerFont(TTFont('R',str(r)))
            fm.registerFont(TTFont('B',str(b if b.exists() else r)))
            if ord('中') in fm.getFont('R').face.charWidths:return
        except Exception:continue
    raise ValueError('请在 config.json 的 font 设置支持中文的 TrueType 字体相对路径')
def width(s,z,f='R'):return fm.stringWidth(s,f,z)
def wrap(s,w,z,f):
    lines=[];a=''
    for word in re.findall(r'[A-Za-z0-9]+(?:[.:/][0-9]+)*%?|.',s):
        if a and width(a+word,z,f)>w:
            cut=len(a)
            if word in '、，。：；？！）》”％…）】' or a[-1] in '《（“【':
                cut-=1
                while cut>1 and a[cut-1].isascii() and a[cut-1].isalnum():cut-=1
            lines.append(a[:cut].rstrip());a=a[cut:].lstrip()
        a=(a+word).lstrip()
    if a:lines.append(a)
    if any(width(line,z,f)>w+0.15 for line in lines):raise ValueError('过长的单词或数字 '+s[:24])
    return lines
def paint(c,section,i,total,date,edition,z,spacing):
    def label(x,y,s,size=10,color=ink,f='R'):
        if x+width(s,size,f)>W-X+1:raise ValueError('越界 '+s)
        c.setFillColor(HexColor(color));c.setFont(f,size);c.drawString(x,H-y,s)
    def box(x,y,w,h,color):
        c.setFillColor(HexColor(color));c.rect(x,H-y-h,w,h,fill=1,stroke=0)
    def para(x,y,words,size,step,color=ink,f='R'):
        for j,line in enumerate(words):label(x,y+size+j*step,line,size,color,f)
        return y+len(words)*step
    name,title=map(str.strip,section[0].split('|',1))
    c.bookmarkPage('p'+str(i));c.addOutlineEntry(name+'  /  '+title,'p'+str(i))
    box(0,0,W,H,'#FFFEFA')
    label(X,33,'GS_S    /    '+name,10.2,green,'B')
    when=date+'    '+edition
    label(W-X-width(when,9.6),33,when,9.6,grey)
    box(X,44,B,1.3,green)
    ts=min(24, B*24/width(title,24,'B'))
    if ts<18:raise ValueError('请缩短标题 '+title)
    label(X,81,title,ts,ink,'B')
    y=94;gap=11*spacing;step=z*1.56*spacing
    notes=[];urls=[];row=0
    for line in section[1:]:
        if isinstance(line, ImageReader):
            iw,ih=line.getSize()
            height=B*ih/iw
            c.drawImage(line,X,H-y-height,width=B,height=height)
            y+=height+gap
            continue
        if line.startswith('@ '):notes.append(line[2:]);continue
        if line.startswith('['):
            urls.extend(re.findall(r'\[([^]]+)\]\((https?://[^ )]+)\)',line));continue
        if line.startswith('|'):
            cells=[v.strip() for v in line.strip('|').split('|')]
            if set(''.join(cells))<=set('-: '):continue
            sizes={2:[.32,.68],3:[.20,.36,.44],4:[.27,.23,.23,.27]}[len(cells)]
            size=z-1.0;lead=size*1.47*spacing
            chunks=[wrap(cell,frac*B-14,size,'B' if row==0 or j==0 else 'R') for j,(cell,frac) in enumerate(zip(cells,sizes))]
            height=max(map(len,chunks))*lead+12
            box(X,y,B,height,('#CEE6E1' if not row else ('#F1F6F3' if row%2 else '#F9FBF9')))
            x=X
            for j,(chunk,frac) in enumerate(zip(chunks,sizes)):
                para(x+7,y+5,chunk,size,lead,green if not row or not j else ink,'B' if row==0 or j==0 else 'R')
                x+=B*frac
            box(X,y+height-.5,B,.5,'#CBDCD9')
            y+=height;row+=1;continue
        if row:y+=gap;row=0
        if line.startswith('### '):
            y=para(X,y+2,wrap(line[4:],B,z+1.7,'B'),z+1.7,(z+1.7)*1.35,green,'B')+5*spacing
        elif line[:2] in ('> ','! '):
            dark=line.startswith('>')
            key,body=line[2:].split('|',1)
            pieces=wrap(body.strip(),B-26,z,'R')
            h=36+len(pieces)*step
            box(X,y,B,h,navy if dark else pale)
            if not dark:box(X,y,3,h,green)
            label(X+13,y+19,key.strip(),z+.4,'#A7F0D9' if dark else green,'B')
            para(X+13,y+26,pieces,z,step,'#FFFFFF' if dark else ink)
            y+=h+gap
        elif line.startswith('~ '):
            y=para(X,y,wrap(line[2:],B,z-1.4,'R'),z-1.4,step*.91,orange)+gap
        else:y=para(X,y,wrap(line,B,z,'R'),z,step)+gap
    if y-gap>745:return False
    box(X,752,B,.75,'#8FABA8')
    note='  '.join(notes)
    if width(note,9.1)>B:raise ValueError('缩短页脚 '+note)
    label(X,769,note,9.1,grey)
    x=X
    for name,url in urls:
        w=width(name,9.3)
        if x+w>W-X-54:raise ValueError('缩短链接标题')
        label(x,789,name,9.3,green);box(x,791,w,.45,green)
        c.linkURL(url,(x,H-795,x+w,H-777),relative=0,thickness=0)
        x+=w+12
    label(X,808,'公开行为研究    /    模拟判断，不代表本人表态或交易建议',8.4,grey)
    label(W-X-39,789,f'{i:02} / {total:02}',9.4,green,'B')
    return True
def render(src):
    src=(ROOT/src).resolve()
    if ROOT not in src.parents or src.suffix!='.md':raise ValueError('需要项目内 Markdown 稿')
    lines=[s.strip() for s in src.read_text('utf-8-sig').splitlines() if s.strip()]
    date,edition=map(str.strip,lines[0].removeprefix('# ').split('|',1))
    pages=[]
    for line in lines[1:]:
        if line.startswith('## '):pages.append([line[3:]])
        else:pages[-1].append(line)
    if not pages:raise ValueError('缺正文')
    if '盘前' in edition or '盘前' in src.stem:
        first='\n'.join(pages[0])
        quiet='未发现可验证的重大增量' in first
        if '隔夜' not in pages[0][0] or '影响' not in first:
            raise ValueError('盘前第一页请按重要性整理隔夜消息及影响')
        if not quiet and not re.search(r'^### 0?1[ .、　]',first,re.M):
            raise ValueError('首条重大消息用三级标题 01 开头，无增量请标明缺口')
        if not quiet and not re.search(r'(?m)^\[[^]]+\]\(https?://',first):
            raise ValueError('请附可核对的消息来源链接')
    for page in pages:
        if '|' not in page[0] or len(page)<2:raise ValueError('缺少栏目、标题或正文')
        if not any(line.startswith('@ ') for line in page):
            raise ValueError('请用 @ 补充页脚依据：'+page[0])
    fonts()
    available=set(fm.getFont('R').face.charWidths)&set(fm.getFont('B').face.charWidths)
    missing={ch for ch in ''.join(lines) if ord(ch) not in available and not ch.isspace()}
    if missing:raise ValueError('字体缺字 '+str(missing))
    for page in pages:
        for idx,line in enumerate(page[1:],1):
            img=re.fullmatch(r'!\[[^]]*\]\(([^)]+\.png)\)',line,re.I)
            if img:
                path=(src.parent/img[1]).resolve()
                if ROOT not in path.parents:raise ValueError('插图必须位于项目目录内')
                page[idx]=ImageReader(str(path))
    out=io.BytesIO();c=Canvas(out,pagesize=(W,H),pageCompression=1,invariant=1)
    c.setTitle('GS_S｜'+date+' '+edition);c.setAuthor('GS_S')
    for i,page in enumerate(pages,1):
        for z,t in [(13.5,1.05),(13.3,1),(13,1),(12.8,.98),(12.6,.96),(12.3,.96),(12,.95),(11.8,.92)]:
            if paint(Canvas(io.BytesIO(),pagesize=(W,H)),page,i,len(pages),date,edition,z,t):break
        else:raise ValueError(f'第{i}页过长，请拆页或删减重复信息')
        print(i,z,page[0])
        paint(c,page,i,len(pages),date,edition,z,t);c.showPage()
    c.save()
    dest=report_pdf(src)
    dest.parent.mkdir(exist_ok=True,parents=True)
    # A failed render must leave the previous PDF intact.
    import tempfile
    with tempfile.NamedTemporaryFile(dir=dest.parent,delete=False,suffix='.part') as tmp:
        tmp.write(out.getvalue())
    try:Path(tmp.name).replace(dest)
    finally:Path(tmp.name).unlink(missing_ok=True)
    return dest
if __name__=='__main__':print(render(Path(sys.argv[1])))
