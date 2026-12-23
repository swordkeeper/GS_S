const $ = id => document.getElementById(id);
const previous={review:'旧版 · 新帖核验与模型反馈',morning:'旧版 · 隔夜信息与盘前报告',noon:'旧版 · 早盘总结与午后推演',close:'旧版 · 收盘核验与次日初判'};
const paths={
  update:'M5 20h14M12 3v12m-5-5 5 5 5-5M3 15v5h18v-5',
  compare:'M4 4v16h16M8 14l4-4 4 2 5-8M8 18l5-3 4 1 4-4',
  midday:'M12 2v2m0 16v2M2 12h2m16 0h2M5 5l1.5 1.5M19 19l-1.5-1.5M19 5l-1.5 1.5M5 19l1.5-1.5M17 12a5 5 0 1 1-10 0 5 5 0 1 1 10 0',
  closing:'M3 3v18h18M7 16v-4m5 4V9m5 7V6M7 8l5-4 5-1',
  premarket:'M3 17h18M6 14a6 6 0 0 1 12 0M12 2v3M3 6l2 2m16-2-2 2M6 21h12',
  opening:'M4 4v16h17M7 15l4-5 4 2 6-8m-5 0h5v5'
};
function titleOf(key){return info.tasks?.find(t=>t.key===key)?.name||previous[key]||key}
const links=[
  ['当前理解','知识节点/总大脑.md','M4 3h6l2 2 2-2h6v16h-6l-2 2-2-2H4zM12 5v16'],
  ['每日档案','知识节点/每日档案.html','M3 5h18v16H3zM3 10h18M8 3v4m8-4v4M8 15h3'],
  ['逐篇研究','知识节点/01_理解/2026/逐篇研究.html','M5 3h14v18H5zM9 8h6m-6 4h6m-6 4h3'],
  ['知识节点','知识节点/打开知识节点.html','M12 3l10 5-10 5L2 8zM2 12l10 5 10-5M2 16l10 5 10-5'],
  ['方法与规程','知识节点/每日操作.md','M3 7h18M3 17h18M8 4v6m8 4v6']
];
const icon=(d,size=22)=>'<svg width="'+size+'" height="'+size+'" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="'+d+'"/></svg>';
const esc=s=>String(s).replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
let info, today, runs=[], page=0, busy=false, polling, current, revision=0;
function fileUrl(path){return info.library+'/files/'+path.split('/').map(encodeURIComponent).join('/')}
function link(path,body){return '<a class="row" target="_blank" rel="noopener" href="'+fileUrl(path)+'">'+body+'</a>'}
function alertText(text=''){$('alert').hidden=!text;$('alert').textContent=text}
async function api(path,opts){
  const res=await fetch('/api/'+path,{signal:AbortSignal.timeout(18000),...opts});
  const data=await res.json();
  if(!res.ok)throw Error(data.error||'读取失败');
  return data;
}
function waves(){
  const c=$('waves'),ctx=c.getContext('2d');
  c.width=1600;c.height=440;ctx.scale(2,2);
  const grad=ctx.createLinearGradient(0,0,800,0);
  ['#78f3cb00','#6ad6bb42','#75e4cbb0','#82e7bd62'].forEach((color,i)=>grad.addColorStop(i/3,color));
  ctx.strokeStyle=grad;ctx.lineWidth=.88;
  for(let i=0;i<45;i++){
    ctx.beginPath();ctx.moveTo(0,155+i*2);
    ctx.bezierCurveTo(135,220-i*3,215,30+i*5,347,112+i*2);
    ctx.bezierCurveTo(518,215-i*2,560,-100+i*6,800,48+i*4);ctx.stroke();
  }
}
function summary(){
  const d=info;
  $('date').textContent=new Date(d.time).toLocaleDateString('zh-CN',{timeZone:'Asia/Shanghai',year:'numeric',month:'long',day:'numeric',weekday:'long'});
  $('metrics').innerHTML=[[d.posts,'原帖'],[d.comments,'留言与回复'],[d.images,'图片'],[d.model,'模型版本']].map(([n,t])=>'<div><b>'+(n?.toLocaleString()??'—')+'</b><span>'+t+'</span></div>').join('');
  $('reader').href=$('searchPosts').href=d.library+'/';
  $('links').innerHTML=links.map(([t,p,i])=>link(p,icon(i,19)+'<strong>'+t+'</strong><small>'+(t==='当前理解'?(d.rules??'—')+' 条规则':t==='每日档案'&&d.pending?'待核 '+esc(d.pending):'')+'</small>↗')).join('');
  const pdfs=Object.keys(d.files).filter(p=>p.startsWith('输出/')&&p.endsWith('.pdf'));
  const date=p=>p.match(/20\d{6}/)?.[0]||'';
  pdfs.sort((a,b)=>date(b).localeCompare(date(a))||b.localeCompare(a,'zh-CN'));
  $('reports').innerHTML=pdfs.slice(0,5).map(p=>{
    const day=date(p).replace(/(\d{4})(\d\d)(\d\d)/,'$1-$2-$3');
    const name=p.split('/').pop().replace(/\.pdf$/,'').replace(/^20\d{6}_/,'').replace(/^GS_S_20\d{6}$/,'原始封存预测');
    return link(p,'<span class="pdf">PDF</span><strong>'+esc(name)+'</strong><small>'+day+'</small>'+icon('M7 17L17 7M7 7h10v10',16));
  }).join('')||'<p>尚无报告</p>';
  $('setup').innerHTML='<span>原帖入库至 '+esc(d.last??'未知')+'</span><span>'+(d.cli?'Codex CLI 已找到':'未找到 Codex CLI')+'</span><span>点击更新时自动核对公众号</span>';
  const signature=JSON.stringify(d.tasks||[]);
  if($('tasks').dataset.content!==signature){
    $('tasks').dataset.content=signature;
    $('tasks').innerHTML=(d.tasks||[]).map(({key,name,time,opens,description},i)=>
      '<button class="task '+key+'" data-task="'+key+'"><span class="stage"><span class="number">0'+(i+1)+'</span>'+(opens?esc(opens)+' 起 · ':'')+esc(time)+'<span class="mark"></span></span>'+
      '<span class="label">'+icon(paths[key],21)+'<strong>'+esc(name)+'</strong></span><span class="desc">'+esc(description)+'</span>'+
      '<span class="bottom"><small></small><span class="play">'+icon('M6 4v16l13-8z',15)+'<em>运行</em></span></span></button>'
    ).join('');
    for(const btn of $('tasks').children)btn.onclick=()=>start(btn.dataset.task);
  }
  alertText(d.errors.join(' · '));
}
function fileType(p){
  const ext=p.split('.').pop().toUpperCase();
  return ['JPG','JPEG','PNG'].includes(ext)?'图片':['PY','CMD','SQL','JS','CSS','PS1','CS','IN'].includes(ext)?'代码':ext;
}
function library(){
  let folder='';
  try{folder=decodeURIComponent(location.hash.slice(7))}catch{}
  const q=$('query').value.trim().toLowerCase(),type=$('type').value;
  const entries=Object.entries(info.files).filter(([p])=>(!folder||p.startsWith(folder+'/'))&&(!type||fileType(p)===type)&&p.toLowerCase().includes(q));
  $('tags').innerHTML=['','输出','知识节点','知识节点/01_理解','知识节点/02_预测','知识节点/03_核验','知识节点/04_进化','知识节点/05_辅助知识','管理/运行日志','管理','源码','工作台','展示'].map(p=>'<a class="'+(folder===p?'active':'')+'" href="#files/'+p+'">'+(p.split('/').pop().replace(/^\d+_/,'')||'全部')+'</a>').join('');
  $('count').textContent=entries.length+' 份资料';
  const size=24, pages=Math.max(1,Math.ceil(entries.length/size));
  page=Math.min(page,pages-1);
  $('list').innerHTML=entries.slice(page*size,page*size+size).map(([p,n])=>link(p,'<span class="ext">'+esc(fileType(p))+'</span><strong>'+esc(p.split('/').pop())+'<small>'+esc(p)+'</small></strong><small>'+Math.max(1,Math.round(n/1024))+' KB</small>↗')).join('')||'<p>没有匹配的文件。</p>';
  $('pager').innerHTML='<button id="prev" '+(page?'':'disabled')+'>上一页</button> '+(page+1)+' / '+pages+' <button id="next" '+(page+1<pages?'':'disabled')+'>下一页</button>';
  $('prev').onclick=()=>{page--;library();scrollTo(0,0)};
  $('next').onclick=()=>{page++;library();scrollTo(0,0)};
}
function route(){
  if(!info)return;
  current=location.hash.split('/')[0].slice(1);
  if(!['files','runs'].includes(current))current='home';
  for(const id of ['home','files','runs'])$(id).hidden=current!==id;
  document.querySelectorAll('nav a').forEach(a=>a.classList.toggle('active',a.hash==='#'+current));
  if(current==='files')library();
}
function result(text){
  return esc(text).replace(/\[([^\]\n]+)\]\(([^)\n]+)\)/g,(match,label,raw)=>{
    const p=Object.keys(info.files).find(p=>raw.replaceAll('\\','/').endsWith(p));
    return p?'<a target="_blank" rel="noopener" href="'+fileUrl(p)+'">'+label+' ↗</a>':match;
  });
}
function renderRuns(){
  const top=runs[0],running=top&&!top.ended;
  const cards=[...$('tasks').children];
  const states=today?.states||{};
  $('clock').textContent=today?'北京时间 '+today.time.slice(11,16):'时间待同步';
  let count=0;
  for(const b of cards){
    const key=b.dataset.task, state=states[key], active=running&&top.task===key;
    const noCli=key!=='update'&&!info.cli;
    const lock=!state?'等待同步':state.block|| (noCli?'未找到 Codex':'');
    const done=state?.result, partial=done?.partial;
    if(done)count++;
    b.disabled=!!(running||busy||lock);
    b.classList.toggle('running',!!active);
    b.classList.toggle('locked',!!lock&&!active);
    b.classList.toggle('done',!!done&&!partial);
    b.classList.toggle('partial',!!partial);
    b.querySelector('.mark').innerHTML=done?(partial?'◐ 已执行':'✓ 今日已做'):'';
    const label=done?[done.hm,done.status].filter(Boolean).join(' · '):'';
    b.title=active?top.message:lock||'仅手动运行本项';
    b.querySelector('small').textContent=active?'正在执行':label||lock||'今日未运行';
    const action=active?top.status:lock?'未开放':done?'再次运行':'运行';
    const glyph=lock?'M6 10h12v10H6z M8 10V7a4 4 0 0 1 8 0v3':
      done?'M4 4v6h6M4 10a8 8 0 1 1 1 7':'M6 4v16l13-8z';
    b.querySelector('.play').innerHTML=icon(glyph,15)+'<em>'+esc(action)+'</em>';
  }
  $('dailyCount').textContent=today?'今日已执行 '+count+' / '+cards.length:'';
  $('segments').innerHTML=cards.map(b=>'<i class="'+(b.classList.contains('done')?'done':b.classList.contains('partial')?'partial':'')+'"></i>').join('');
  $('activity').innerHTML=top?'<div class="lastRun"><a href="#runs">'+(running?'正在运行':'最近运行')+' · '+esc(titleOf(top.task))+'　'+esc(top.status)+'　查看记录 →</a>'+
    (running||!previous[top.task]?'<p>'+esc(top.message.slice(0,180))+(top.message.length>180?'…':'')+'</p>':'')+'</div>':'';
  $('history').innerHTML=runs.map(r=>'<article><div class="heading"><h2>'+esc(titleOf(r.task))+'</h2><b>'+esc(r.status)+'</b></div><small>'+r.started.slice(0,19).replace('T',' ')+' — '+(r.ended?.slice(0,19).replace('T',' ')||'进行中')+'</small><div class="result">'+result(r.message)+'</div></article>').join('')||'<article class="empty">还没有运行记录。点击工作台的研究按钮后，进度与结果会显示在这里。</article>';
}
async function sync(full=false){
  clearTimeout(polling);
  const request=++revision;
  try{
    const day=await api('day'),latest=day.runs;
    if(request!==revision)return;
    const refresh=full||!info||!today||day.time.slice(0,10)!==today.time.slice(0,10)||
      latest[0]?.id!==runs[0]?.id||latest[0]?.ended!==runs[0]?.ended;
    if(refresh){
      const data=await api('overview');
      if(request!==revision)return;
      info=data;info.time=day.time;summary();route();
    }
    const changed=refresh||day.time.slice(0,16)!==today.time.slice(0,16)||
      JSON.stringify(day.states)!==JSON.stringify(today.states)||JSON.stringify(latest)!==JSON.stringify(runs);
    today=day;runs=latest;
    if(changed)renderRuns();
    $('status').textContent='本机在线';$('status').className='online';
  }catch(e){
    if(request!==revision)return;
    today=null;
    if(info)renderRuns();
    $('status').textContent='连接中断';$('status').className='';
    alertText('连接失败，请双击“打开工作台.cmd”重新打开。');
  }finally{
    if(request===revision){
      const nextMinute=today?(60-Number(today.time.slice(17,19)))*1000:15000;
      polling=setTimeout(()=>sync(),Math.min(nextMinute,runs[0]&&!runs[0].ended?2500:15000));
    }
  }
}
document.addEventListener('visibilitychange',()=>{if(!document.hidden)sync(true)});
async function start(task){
  if(busy||!info||!today?.states[task]||today.states[task].block)return;
  busy=true;renderRuns();alertText();
  try{
    await api('runs',{method:'POST',headers:{'Content-Type':'application/json','X-GS-Token':info.token},body:JSON.stringify({task,id:crypto.randomUUID().replaceAll('-','')})});
    await sync(true);
  }catch(e){await sync(true);alertText(e.message)}
  finally{busy=false;renderRuns()}
}
$('refresh').innerHTML=icon('M20 10a8 8 0 1 0-1 7M20 4v6h-6',18);
$('refresh').onclick=()=>sync(true);
window.onhashchange=()=>{page=0;route();scrollTo(0,0)};
$('query').oninput=$('type').onchange=()=>{page=0;library()};
waves();sync(true);
