from pathlib import Path
import os,subprocess,tempfile,json,re,sys
os.chdir(Path(__file__).resolve().parents[1])
out=Path('进度/测试').resolve()
out.mkdir(exist_ok=True)
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[2]/'源码'/'src'))
import project_settings as cfg
chrome=cfg.browser()
if not chrome:raise RuntimeError('请在 config.json 指定浏览器')
def test(file,w,h,name,check=False):
 with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as profile:
  args=[chrome,'--headless','--no-first-run','--no-default-browser-check','--disable-background-networking','--disable-extensions','--disable-gpu','--hide-scrollbars','--user-data-dir='+profile,'--window-size='+str(w)+','+str(h),'--virtual-time-budget=700']
  if check:args+=['--dump-dom']
  else:args+=['--screenshot='+str(out/(name+'.png'))]
  proc=subprocess.run(args+[file],stdout=subprocess.PIPE,stderr=subprocess.PIPE,timeout=65,creationflags=subprocess.CREATE_NO_WINDOW)
  if check:
   t=proc.stdout.decode('utf8',errors='replace')
   print(t[-400:])
   assert 'PASS-238' in t[-200:]
  else:
   print(name,proc.returncode,(out/(name+'.png')).exists())
p=Path('逐篇研究.html').resolve()
extra="""<script>
try{
if(document.querySelectorAll('.hero section').length!==12)throw 'report'
if(A.filter(x=>x.extra).length!==7||A.flatMap(x=>x.extra||[]).length!==8)throw 'extra'
if(A.flatMap(x=>x.entry||[]).length!==166||M['2026-07-21'].series.length!==5)throw 'data'
const deepCases=A.filter(x=>x.deep)
if(deepCases.length!==25||deepCases.filter(x=>x.deep.rows).length!==23||A.flatMap(x=>x.cs).filter(c=>c.a).length!==798)throw 'deep'
for(let x of deepCases){
 const z=x.deep
 if(z.rows&&(!(z.stamp<x.clock)||z.rows.some(r=>r[3].length!==48)))throw x.key
}
daypage(A.find(x=>x.key==='1218'))
if(document.querySelectorAll('.readPart').length!==14)throw 'linecase'
document.querySelector('[data-ch="all"]').click()
if(document.querySelectorAll('.readPart[open]').length!==14)throw 'line-toggle'
let menu=document.querySelector('.minuteCase select')
for(let g=0;g<7;g++){
 menu.selectedIndex=g;menu.dispatchEvent(new Event('input',{bubbles:true}))
 let mm=document.querySelector('.minuteCase input')
 for(let i=0;i<=50;i++){mm.value=i;mm.dispatchEvent(new Event('input',{bubbles:true}))
 if(/undefined|NaN/.test(document.querySelector('.minuteData').textContent))throw 'minute'}
}
daypage(A.find(x=>x.key==='1210'))
let slider=document.querySelector('.deepControls input')
slider.value=4;slider.dispatchEvent(new Event('input',{bubbles:true}))
if(!document.querySelector('.barData').textContent.includes('22.75'))throw 'vwap'
document.querySelector('[data-resetbar]').click()
document.querySelector('[data-step="1"]').click()
if(!document.querySelector('.deepTime').textContent.includes('事后'))throw 'post-time'
daypage(A.find(x=>x.key==='1202'))
slider=document.querySelector('.deepControls input')
slider.value=27;slider.dispatchEvent(new Event('input',{bubbles:true}))
if(!document.querySelector('.deepTime').textContent.includes('13:15'))throw 'missing'
picker();mode='day';listing()
for(let x of A){last=x.key;daypage(x);if(!$('main').textContent.includes(x.note)||!$('main').textContent.includes('日涨停家数')||$('main').textContent.includes('undefined')||$('main').querySelectorAll('.comment').length!==x.cs.length+x.cs.filter(c=>c.a).length)throw x.key}
$('term').value='利欧股份';$('term').dispatchEvent(new Event('input'));if(results.length<10) throw 'search'
$('reset').click();if(results.length!==238)throw 'reset'
$('blind').click();if($('main').querySelector('.note'))throw 'blind'
$('reveal').click();if(!$('main').querySelector('.note'))throw 'reveal'
document.body.innerHTML='PASS-238'
}catch(e){document.body.innerHTML='FAIL '+e+' '+e.stack}
</script>"""
q=out/'check.html';q.write_text(p.read_text(encoding='utf8').replace('</html>',extra+'</html>'),encoding='utf8')
try:test(q.as_uri(),1320,900,'check',True)
finally:q.unlink(missing_ok=True)
if 'quick' not in sys.argv:
 for k,w,h,n in [('',1380,940,'report'),('#d1210',1360,930,'sample')]:test(p.as_uri()+k,w,h,n)
 frame=out/'screen.html'
 frame.write_text('<style>*{margin:0;border:none}iframe{width:390px;height:840px}</style><iframe src="'+p.as_uri()+'#d0806"></iframe>',encoding='utf8')
 try:test(frame.as_uri(),740,845,'phone')
 finally:frame.unlink(missing_ok=True)
