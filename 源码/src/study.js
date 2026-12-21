// The live database owns all posts, pictures and discussion. Only annotations come from the snapshot.
let study={}, byId=new Map(), byDay=new Map(), searchNotes=new Map(),filterValue='';
let layout=storage.get('layout','compare'),pane='text',tab='day',masked=false,uncover=false;
let reportSection='top',reportOffset=0,reportWidth=0,reportBuilt=false,sideChapter='top',sideOffset=0;
const current=()=>byId.get(active?.id);
const sizeOK=()=>matchMedia('(min-width:1000px)').matches;
const dname=k=>k.slice(0,2)+'/'+k.slice(2);
const dec=x=>x==null?'—':Number(x).toFixed(2);
const pct=x=>x==null?'—':'<span class="'+(x>0?'red':x<0?'green':'neutral')+'">'+(x>0?'+':'')+dec(x)+'%</span>';
const srcLink=(url,t)=>/^https:\/\//i.test(url)?'<a class="srcLink" target="_blank" rel="noopener noreferrer" href="'+safe(url)+'">'+safe(t)+icon('external')+'</a>':safe(t);
const dayLink=(k,t,cls='dateLink')=>!byDay.has(k)?safe(t):'<button class="'+cls+'" data-case="'+safe(k)+'">'+safe(t)+'</button>';
function setupStudy(library){
 if(!['compare','read','study'].includes(layout))layout='compare';
 study=library;
 for(let x of library.A||[]){
  if(index.get(x.id)?.day!==x.day)continue;
  byId.set(x.id,x);byDay.set(x.key,x);
  searchNotes.set(x.id,[x.tag,x.note,x.deep?.title,x.deep?.linecase?.chapters.flat(2).join(' '),...(x.deep?.parts||[]).flat(),...x.stocks.map(y=>y.n+' '+y.code+' '+y.a),
   ...(x.entry||[]).map(y=>y.join(' ')),...(x.extra||[]).map(y=>y.join(' '))].join(' '));
 }
 $$('.reports').forEach(b=>b.hidden=!byId.size);
 $('#filterLine').hidden=!byId.size;
 if(!byId.size)$('#query').placeholder='搜索标题、正文和留言';
}
function mergeResults(q,rows){
 let m=new Map(rows.map(r=>[r.id,r]));
 for(let [id,text] of searchNotes){
  if(m.has(id))continue;
  let i=text.toLowerCase().indexOf(q.toLowerCase());
  if(i>=0)m.set(id,{id,seq:0,study:true,snippet:(i>13?'…':'')+text.slice(Math.max(i-13,0),i+q.length+34)});
 }
 return posts.filter(p=>m.has(p.id)).map(p=>m.get(p.id));
}
function passes(p){
 const x=byId.get(p.id),f=filterValue;
 if(!f)return true;
 if(f==='pic')return !!p.images;
 if(!x)return false;
 if(f==='off')return !study.M[x.day];
 if(f==='buy')return !!x.entry?.length;
 if(f==='research')return true;
 return x.stocks.some(s=>(f==='buyAll'?'+补':f==='sell'?'-':'T').includes(s.k));
}
function setFilter(f){filterValue=f;$('#filter').value=f}
function listing(){
 const base=mode==='calendar'?(filterValue?posts:posts.filter(p=>p.day.startsWith(month))):
  mode==='stars'?posts.filter(p=>stars.has(p.id)):hits.map(h=>({...index.get(h.id),...h}));
 return base.filter(passes);
}
function neighbors(){
 if(!active)return [];
 let arr=(mode==='calendar'&&!filterValue)?posts:listing();
 let j=posts.findIndex(p=>p.id===active.id);
 let i=arr.findIndex(p=>p.id===active.id);
 if(i>=0)return [arr[i+1],arr[i-1]];
 return [arr.find(p=>posts.indexOf(index.get(p.id))>j),arr.findLast(p=>posts.indexOf(index.get(p.id))<j)];
}
function turn(i){let p=neighbors()[i];if(p)openPost(p.id,p.seq||0)}
function refreshTurns(){
 if(!active)return;
 let pair=neighbors();
 $('#earlier').disabled=!pair[0];$('#later').disabled=!pair[1];
 let status=mode==='stars'?'我的收藏':mode==='search'?'搜索结果':'';
 if(filterValue)status+=(status?' · ':'')+$('#filter').selectedOptions[0].textContent;
 if(status)status+='　'+listing().length+' 篇';
 html('#status',status?'<button id="clearMode">'+safe(status)+icon('x')+'</button>':'');
 if(!status&&byId.size){
  html('#status','<button id="studied">'+(current()?'':'当前仅原帖　')+'已分析 '+byId.size+' 篇 '+icon('down')+'</button>');
  on('#studied',()=>{openList('calendar',true)});
 }
 if(status)on('#clearMode',()=>{setFilter('');viewMode('calendar');show()});
 $$('#turn button').forEach((b,i)=>{
  let p=pair[i];b.disabled=!p;
  if(p){b.dataset.open=p.id;b.dataset.seq=p.seq||0}else delete b.dataset.open;
  b.querySelector('span').lastChild.textContent=p?.title||'已到尽头';
 });
}
function openList(m,research=false){
 closeReport(true);show();
 setFilter(research?'research':'');
 if(m!==mode||query)viewMode(m);
 if(m==='calendar')month=active?.day.slice(0,7)||month;
 drawList(true);show('left');
}
function setLayout(l,save=true){
 layout=l;
 if(save)storage.set('layout',l);
 arrange();
}
function setPane(p){
 pane=p;document.body.dataset.pane=p;
 $$('[data-pane]').filter(b=>b.tagName==='BUTTON').forEach(b=>{b.classList.toggle('picked',b.dataset.pane===p);b.setAttribute('aria-pressed',String(b.dataset.pane===p))});
}
function arrange(){
 let has=!!current();
 let view=has?(layout==='compare'&&!sizeOK()?'study':layout):'read';
 document.body.dataset.view=view;
 document.body.classList.toggle('hasStudy',has);
 $('#layouts').hidden=!has;
 $('#compactModes button[data-pane="study"]').hidden=!has;
 $$('#layouts button').forEach(b=>{b.classList.toggle('picked',b.dataset.layout===view);b.setAttribute('aria-pressed',String(b.dataset.layout===view))});
 if(!has&&pane==='study')pane='text';
 setPane(pane);
}
function openComments(){
 if(!small()&&document.body.dataset.view==='study')setLayout(sizeOK()?'compare':'read',false);
 setPane('thread');
}
function openAnalysis(){
 if(!current())return;
 if(document.body.dataset.view==='read')setLayout(sizeOK()?'compare':'study',false);
 setPane('study');
}
function seeComment(n){
 let c=active.comments.find(v=>v.seq===n);if(!c)return;
 if(only&&!c.author){only=false;gallery=gallery.filter(y=>y.where==='正文');renderComments()}
 openComments();
 for(let row of $$('.cmt.located'))row.classList.remove('located');
 let item=$('#c'+n);item?.classList.add('located');
 item?.scrollIntoView({block:'center',behavior:'instant'});
}
function annotated(text){
 return text.split(/(#\d+)/g).map(t=>{
  let n=Number(t.slice(1));
  if(!/^#\d+$/.test(t)||!active.comments.some(c=>c.seq===n))return highlight(t);
  return '<button class="ref" data-ref="'+n+'" title="定位留言 '+t+'">'+t+'</button>';
 }).join('');
}
function syncStudy(keep){
 const x=current();
 if(!keep){uncover=false;if(tab!=='summary'||!x||masked)tab='day'}
 txt('#datestamp',active.day+' · '+weekday(active.day));
 txt('#mobileComments','留言 '+active.comments.length);
 arrange();refreshTurns();renderStudy(keep);
}

$('#filter').onchange=e=>{setFilter(e.target.value);drawList(true)};
on('#clearFilter',()=>{setFilter('');viewMode('calendar')});
on('#earlier',()=>turn(0));on('#later',()=>turn(1));
window.addEventListener('resize',()=>{if(active)arrange()});

function tape(m,morning){
 if(!m)return '';
 const idx=m.idx;
 const name=morning?'发帖前 · '+m.day.slice(5).replace('-','/')+' 收盘':'收盘后核对';
 const cells=[['涨停',m.up+' 家'],['炸板',m.fail+' 家'],['封板率',m.calc+'%'],['成交额',m.amt||'—']];
 return '<div class="market"><div class="sectionLine"><h3>'+name+'</h3>'+srcLink(m.url,'复盘来源')+'</div>'+
 '<div class="stats">'+cells.map(([k,v])=>'<div><small>'+k+'</small><b>'+v+'</b></div>').join('')+'</div>'+
 (m.warn?'<div class="hint">复算与报道值 '+safe(m.rate)+'% 有差异</div>':'')+
 '<div class="prices">上证 '+pct(idx[0][3])+'　创业板 '+pct(idx[1][3])+'　深成 '+pct(idx[2][3])+'</div>'+
 (morning?'<div class="miniTrend"><small>近'+m.series.length+'日涨停</small><div>'+m.series.map(v=>'<b style="--size:'+Math.round(30*v/Math.max(1,...m.series))+'px">'+v+'</b>').join('')+'</div></div>':'')+
 (m.example?'<p class="strongEx">强股举例　'+safe(m.example)+'</p>':'')+
 '<div class="news">'+srcLink(m.url,m.title)+' <small>'+safe(m.t)+'</small></div></div>';
}
function spark(y){
 const a=y.trail;if(!a)return '—';
 let lo=Math.min(...a),diff=Math.max(...a)-lo||1;
 let pts=a.map((v,i)=>(i*12+2)+','+(20-(v-lo)*16/diff).toFixed(1)).join(' ');
 return '<svg class="spark" viewBox="0 0 64 23" aria-label="此前六次收盘走势"><polyline points="'+pts+'" fill="none" stroke="currentColor" stroke-width="1.6" /></svg>';
}
function stockBtn(y){
 return '<button data-stock="'+safe(y.n)+'" class="stockBtn" title="查找所有相关原帖与解读">'+highlight(y.n)+'</button>';
}
function table(head,rows){
 return '<div class="tableScroll"><table><thead><tr>'+head.map(v=>'<th>'+v+'</th>').join('')+'</tr></thead><tbody>'+
 rows.map(row=>'<tr>'+row.map(v=>'<td>'+v+'</td>').join('')+'</tr>').join('')+'</tbody></table></div>';
}
function label(y){
 let k=y.k==='+'||y.k==='补'?'in':y.k==='-'?'out':'other';
 return '<span class="action '+k+'">'+safe(y.a)+'</span>';
}
function detail(){
 const x=current(),m=study.M[x.day];
 txt('#detailTitle',x.day+'　行情核对');
 html('#detailBody',(m?'<h3>指数</h3>'+table(['指数','开盘','开盘涨跌','收盘','全天'],m.idx.map(([o,c,g,d],i)=>[srcLink(study.sources[i],['上证指数','创业板指','深证成指'][i]),dec(o),pct(g),dec(c),pct(d)])):'')+
 (x.stocks.length?'<h3>个股走势</h3>'+table(['动作 / 标的','此前五日','前收','今开','开盘幅度','最高 / 最低','今收','收盘幅度','次开幅度','次收幅度','行情来源'],
 x.stocks.map(y=>[label(y)+' '+stockBtn(y),spark(y)+' '+pct(y.prev5),dec(y.y),dec(y.q?.[0]),pct(y.gap),dec(y.q?.[2])+' / '+dec(y.q?.[3]),dec(y.q?.[1]),pct(y.change),pct(y.no),pct(y.nc),y.code?srcLink(y.url,y.code):'—'])):'')+
 '<p class="hint">点股名检索文章，点代码查看行情来源。折线按各股此前六个交易日收盘独立缩放，五日涨幅不含当日。开收涨跌以相应前收为基准，次日取下一市场交易日。缺价、休市、样本外显示横线。日线无法确认实际成交价。</p>');
 $('#detail').showModal();
}
function caseMarkup(x){
 const z=x.deep?.linecase;if(!z)return '';
 const btxt=s=>s.split(/(\*\*.*?\*\*|\[[^\]]+\]\([^)]+\)|第(?:2|5|6|7|8|9|10|11|13|15|16|17|18|19|20)条)/g).map(t=>{
  if(t.startsWith('**'))return '<b>'+safe(t.slice(2,-2))+'</b>';
  const m=t.match(/^\[([^\]]+)\]\(([^)]+)\)$/);
  if(m){
   let k=m[2].match(/#d(\d{4})$/);
   if(k)return dayLink(k[1],m[1]);
   if(m[2].startsWith('https://'))return srcLink(m[2],m[1]);
  }
  if(/^第\d+条$/.test(t))return '<button class="ref" data-ref="'+Number(t.slice(1,-1))+'">'+safe(t)+'</button>';
  return safe(t)
 }).join('');
 const ppt=t=>{
  if(t.startsWith('|')){
   const r=t.split('\n').map(l=>l.split('|').slice(1,-1).map(v=>safe(v.trim())));
   return table(r[0],r.slice(2));
  }
  return t.startsWith('> ')?'<blockquote>'+btxt(t.slice(2))+'</blockquote>':'<p>'+btxt(t)+'</p>'
 };
 const sections=z.chapters.map(([heading,body],i)=>'<details class="readPart" '+(i===0?'open':'')+'><summary>'+safe(heading)+'</summary>'+body.map(ppt).join('')+'</details>').join('');
 return '<div class="lineRead"><div class="caseKicker">逐句复盘　·　14 节</div><h3>三笔旧仓，为什么只留网安？</h3>'+z.intro.map(ppt).join('')+
 '<div class="caseSteps"><button data-ch="5">卖芯片</button><button data-ch="6">九安两次进场</button><button data-ch="8">买中广核</button><button data-ch="11">板位统计</button><button data-ch="all">展开全文</button></div>'+
 '<details class="minuteCase" open><summary>一分钟对照　·　开盘至发帖前</summary><select aria-label="选择参照组">'+Object.keys(caseGroups).map(t=>'<option>'+t+'</option>').join('')+'</select><div class="caseSteps"><button data-tick="-1" aria-label="前一分钟">−</button><input aria-label="开盘至10点20" type="range" min="0" max="50" value="1"><button data-tick="1" aria-label="后一分钟">＋</button></div><div class="minuteData">'+minuteGrid(z,0,1)+'</div><small>09:30 取开盘价，其后按新浪分钟末价。涨跌相对昨收，均价按日内累计额和量估算。封单与本人委托无法由此还原。</small></details>'+sections+
 '<div class="caseKicker">近月版摘记　·　五分钟对照</div></div>';
}
const caseGroups={
 '核方向 · 隔夜排序':'中广核技 兰石重装 百利电气 海陆重工 中核科技 中洲特材 巨轮智能',
 '持仓 · 四次决定':'电科芯片 电科网安 九安医疗 中广核技',
 '网安 · 领涨和跟随':'电科网安 电科芯片 二六三 东信和平 海能达 神州信息 格尔软件 国盾量子',
 '九安 · 独立修复':'九安医疗 浙大网新 航锦科技 每日互动 杭钢股份',
 '指数和光模块':'沪指 创业板 科创50 新易盛 天孚通信 中际旭创 通信ETF 芯片ETF',
 '海南和消费':'海汽集团 海南发展 峨眉山A 西安饮食 中国中免',
 '机器人和国产算力':'首开股份 兆威机电 鸣志电器 机器人ETF 常山北明 荣联科技 拓维信息 华胜天成'
};
function minuteGrid(z,g,i){
 const tim=i<30?'09:'+String(30+i):'10:'+String(i-30).padStart(2,'0');
 const val=v=>v==null?'—':v.toFixed(v<2?3:2);
 const r=Object.values(caseGroups)[g].split(' ').map(n=>{
  const v=z.prices[n],a=v[i];
  return [safe(n),pct(v[0][1]),pct(a[1]),val(a[0]),val(a[4]),val(a[2]),val(a[3])];
 });
 return '<b class="deepTime">'+tim+(i?'　分钟结束':'　开盘')+'</b>'+table(['对象','开幅',tim,'价格','均价','高','低'],r);
}
function updateMinute(el,delta=0){
 const box=el.closest('.minuteCase'),key=box.closest('[data-replay]').dataset.replay,slider=box.querySelector('input');
 slider.value=Number(slider.value)+delta;
 box.querySelector('.minuteData').innerHTML=minuteGrid(byDay.get(key).deep.linecase,box.querySelector('select').selectedIndex,Number(slider.value));
}
document.addEventListener('input',e=>{if(e.target.matches('.minuteCase input,.minuteCase select'))updateMinute(e.target)});
document.addEventListener('click',e=>{
 let b=e.target.closest('.lineRead button');if(!b)return;
 if('tick' in b.dataset)updateMinute(b,Number(b.dataset.tick));
 if(!('ch' in b.dataset))return;
 const all=[...b.closest('.lineRead').querySelectorAll('.readPart')];
 if(b.dataset.ch==='all'){
  const expand=all.some(t=>!t.open);
  all.forEach(t=>t.open=expand);b.textContent=expand?'收起全文':'展开全文';return
 }
 let t=all[Number(b.dataset.ch)];t.open=true;t.scrollIntoView({block:'start'});
});
function deepView(x){
 const z=x.deep;if(!z)return '';
 const nav=(k,s)=>k?dayLink(k,s):'';
 const jump=nav(z.newer,'← 较新')+nav(z.older,'往前读 →');
 const head='<div class="deepNav"><span>近月精读　'+String(z.pos).padStart(2,'0')+' / 25</span>'+jump+'</div>';
 const note=z.parts.map(([h,s])=>'<p><b>'+safe(h)+'</b>　'+annotated(s)+'</p>').join('');
 const widget=z.rows?'<details class="deepTape" open><summary>五分钟对照 · 发帖前截至 '+z.stamp+'</summary><div class="deepControls"><button data-step="-1" aria-label="前五分钟">−</button><input aria-label="盘中时间" type="range" min="1" max="48" step="1" value="'+z.cut+'"><button data-step="1" aria-label="后五分钟">＋</button><button data-resetbar>回到帖前</button></div><div class="barData">'+deepTable(z,z.cut)+'</div><small>涨跌相对前收。现价为该段收盘，均价按当日累计成交额与成交量估算。ETF供对比，点击名称可查新浪滚动行情。'+(x.key==='1202'?'直真科技缺13:15数据，此后不估均价。':'')+'</small></details>':'<small>周末预案 · 后续行情仅用于回看。</small>';
 return '<div class="deepRead" data-replay="'+x.key+'">'+head+caseMarkup(x)+'<h3>'+safe(z.title)+'</h3>'+note+widget+'<div class="deepNav">'+jump+'</div></div>';
}
function deepTable(z,j){
 const minutes=(j>24?660:570)+j*5;
 const stamp=String(Math.floor(minutes/60)).padStart(2,'0')+':'+String(minutes%60).padStart(2,'0');
 const money=v=>v==null?'—':Number(v).toFixed(v<2?3:2);
 const rows=z.rows.map(([n,u,y,list])=>{
  const r=list[j-1],change=v=>pct(100*(v/y-1)),name=srcLink(u,n);
  return [name,change(list[0][0]),...(r?[change(r[3]),money(r[3]),money(r[4]),money(r[1]),money(r[2])]:Array(5).fill('—'))];
 });
 return '<b class="deepTime">'+stamp+(j<=z.cut?'　发帖前':'　事后核对 · 发帖时尚未走完')+'</b>'+table(['标的','今开',stamp,'现价','均价','段高','段低'],rows);
}
function readBar(el,step=0){
 const box=el.closest('[data-replay]');if(!box)return;
 const z=byDay.get(box.dataset.replay).deep,input=box.querySelector('input');
 input.value=step===null?z.cut:Number(input.value)+step;
 box.querySelector('.barData').innerHTML=deepTable(z,Number(input.value));
}
document.addEventListener('input',e=>{if(e.target.matches('.deepControls input'))readBar(e.target)});
document.addEventListener('click',e=>{
 let b=e.target.closest('.deepControls button');if(b)readBar(b,b.hasAttribute('data-resetbar')?null:Number(b.dataset.step));
});
function trades(x){
 let entry=(x.entry||[]).map(([n,h,w,k,j])=>'<div class="trade"><strong>'+highlight(n)+'</strong>　'+highlight(h)+'<p>'+annotated(w)+'</p>'+(k==='-'?'<small>'+safe(j)+'</small>':dayLink(k,dname(k)+' '+j+' →'))+'</div>').join('');
 let extra=(x.extra||[]).map(([n,k,w])=>'<div class="trade"><strong>'+safe(n)+'</strong>　跨帖核对<p>'+safe(w)+'</p>'+dayLink(k,dname(k)+' 后文核对 →')+'<small>　单列，未计入主样本</small></div>').join('');
 let back=(x.back||[]).map(([d,n])=>dayLink(d,'← '+dname(d)+' '+n+' 买入依据')).join(' ');
 return entry+extra+back?'<div class="studyBlock"><h3>交易线索</h3>'+entry+extra+'<div class="backlinks">'+back+'</div></div>':'';
}
function competition(x){
 if(!x.stocks.length)return '';
 let body=x.stocks.map(y=>[label(y)+' '+stockBtn(y),pct(y.prev5),pct(y.gap),pct(y.change),pct(y.no)]);
 return '<div class="studyBlock"><div class="sectionLine"><h3>个股对照</h3><button class="expandLink" data-detail>完整行情 '+icon('arrow')+'</button></div>'+
 table(['动作 / 标的','前五日','今开','今收','次开'],body)+'<div class="hint">点股名检索。后证买入由后文还原，待证和对照不计成交。</div></div>';
}
function monthReview(x){
 let k=x.key.slice(0,2),m=study.ms[k],days=m[2].split(' ');
 return '<div class="tagLine">'+Number(k)+' 月 · 月度回顾</div><h2>'+safe(m[0])+'</h2><p class="monthIntro">'+safe(m[1])+'</p><h3>建议连读</h3><div class="routeList">'+days.map(d=>{
   let b=byDay.get(d);if(!b)return '';
   return '<button data-case="'+d+'" class="'+(d===x.key?'here':'')+'"><time>'+dname(d)+'</time><span>'+safe(index.get(b.id).title)+'<small>'+safe(b.tag)+'</small></span>'+icon('right')+'</button>';
 }).join('')+'</div><button class="toAnnual" data-summary>读 2026 年度总结 '+icon('arrow')+'</button>';
}
function renderStudy(keep=false){
 const x=current();if(!x){html('#studyContent','');return}
 const v=$('#studyContent').scrollTop,m=study.M[x.day],p=study.M[x.pre],hide=masked&&!uncover;
 $('#mask').textContent=masked?'退出遮挡':'遮住分析与后市';
 $('#mask').classList.toggle('masking',masked);
 $$('[data-tab]').forEach(b=>{b.classList.toggle('chosen',b.dataset.tab===tab);b.disabled=hide&&b.dataset.tab!=='day'});
 $('#mask').hidden=tab==='summary';
 $('#studyContent').classList.toggle('summaryView',tab==='summary');
 if(tab==='summary'){renderSideReport();return}
 let before=tape(p,true)+(m&&active.clock>='09:30'?'<div class="opening">今日开盘　上证 '+pct(m.idx[0][2])+'　创业板 '+pct(m.idx[1][2])+'</div>':'');
 let bottom=m?tape(m,false):'<p class="hint">休市日，参考上一个交易日的行情。</p>';
 let reveal=masked?'<button data-mask="reveal" class="reveal">'+(hide?'揭晓分析与后市':'重新遮住分析与后市')+'</button>':'';
 let note='<div class="finding"><div class="tagLine">研究判断　/　'+highlight(x.tag)+'</div><p>'+annotated(x.note)+'</p></div>';
 let foot='<div class="hint footerNote">研究解读可能引用后续回复与次日披露。封板率按涨停与炸板家数复算，日线只供核对。点 # 序号定位原留言。</div><button class="toAnnual" data-summary>读 2026 年度总结 '+icon('arrow')+'</button>';
 let whole=tab==='month'&&!hide?monthReview(x):hide?before+'<p class="hint">已隐藏研究判断、交易线索和后市。原帖与留言仍可见，可能包含后续操作。</p>'+reveal:
 reveal+note+deepView(x)+trades(x)+before+competition(x)+bottom+(m&&!x.stocks.length?'<button data-detail class="expandLink">查看指数明细 →</button>':'')+foot;
 html('#studyContent',whole);$('#studyContent').scrollTop=keep?v:0;
}


// The report is another view of this page. Reader columns stay mounted while the user reads it.
function buildReport(){
 if(reportBuilt||!byId.size)return;
 const template=document.createElement('template');template.innerHTML=study.summary;
 const ok=new Set('DIV H1 H2 H3 P STRONG A SECTION TABLE THEAD TBODY TR TH TD BUTTON'.split(' '));
 for(let el of template.content.querySelectorAll('*')){
  if(!ok.has(el.tagName)){el.remove();continue}
  const attrs=Object.fromEntries([...el.attributes].map(a=>[a.name,a.value]));
  for(let attr of Object.keys(attrs))el.removeAttribute(attr);
  if(['sc','topline'].includes(attrs.class))el.className=attrs.class;
  if(/^s\d+$/.test(attrs.id))el.id=attrs.id;
  if(el.tagName==='A'){
   if(/^#d\d{4}$/.test(attrs.href)){
    el.href=attrs.href;el.dataset.case=attrs.href.slice(2);
   }else if(/^https:\/\//i.test(attrs.href)){
    el.href=attrs.href;el.rel='noopener noreferrer';el.target='_blank';
   }
  }
  if(/^\d{4}$/.test(attrs['data-day']))el.dataset.case=attrs['data-day'];
 }
 $('#reportBody').append(template.content);
 html('#chapters',study.outline.map(([id,t])=>'<button data-heading="'+safe(id)+'"><span>'+safe(t.slice(0,2))+'</span>'+safe(t.slice(2).trim())+'</button>').join(''));
 html('#chapterSelect','<option value="top">2026 年度总结</option>'+study.outline.map(([id,t])=>'<option value="'+safe(id)+'">'+safe(t)+'</option>').join(''));
 $('#chapterSelect').onchange=e=>jumpChapter(e.target.value);
 $('#reportScroll').onscroll=()=>{
  if($('#annual').hidden)return;
  let top=$('#reportScroll').getBoundingClientRect().top;
  let key=$$('#reportBody section').filter(s=>s.getBoundingClientRect().top<=top+66).at(-1)?.id||'top';
  if($('#reportScroll').scrollTop+$('#reportScroll').clientHeight>=$('#reportScroll').scrollHeight-2)key=study.outline.at(-1)[0];
  if(reportSection!==key)markChapter(key);
 };
 reportBuilt=true;
}
function markChapter(id){
 reportSection=id;$('#chapterSelect').value=id;
 $$('#reportIndex [data-heading]').forEach(b=>b.classList.toggle('selected',b.dataset.heading===id));
 let chosen=$('#chapters .selected');if(chosen)chosen.scrollIntoView({block:'nearest'});
 const el=id==='top'?$('#reportBody'):document.getElementById(id);
 const refs=[...new Set([...el.querySelectorAll('[data-case]')].filter(b=>id!=='top'||!b.closest('section')).map(b=>b.dataset.case))].filter(k=>byDay.has(k));
 html('#reportLinks','<div class="tagLine">对照阅读</div>'+(active?'<button class="origin" id="origin">回到当前原帖<b>'+active.day+'　'+safe(active.title)+'</b></button>':'')+
  '<h3>'+(id==='top'?'推荐原帖':'本章关联原帖')+'</h3><div class="routeList">'+refs.map(k=>{let r=byDay.get(k);return '<button data-case="'+k+'"><time>'+dname(k)+'</time><span>'+safe(index.get(r.id).title)+'<small>'+safe(r.tag)+'</small></span>'+icon('right')+'</button>'}).join('')+'</div>'+
  (refs.length?'':'<p class="hint">本章未单独链接原帖。可在目录中选择其他章节。</p>'));
 if($('#origin'))on('#origin',()=>closeReport(true));
}
function jumpChapter(id){
 let el=document.getElementById(id);
 if(!el||!el.closest('#reportBody'))id='top';
 if(id==='top')$('#reportScroll').scrollTop=0;
 else $('#reportScroll').scrollTop+=el.getBoundingClientRect().top-$('#reportScroll').getBoundingClientRect().top-16;
 markChapter(id);
 history.replaceState(null,'','#'+(id==='top'?'summary':id));
}
function openReport(to,record=true){
 if(!byId.size)return;
 const hidden=$('#annual').hidden;
 if(hidden)loading++;
 if(hidden&&record)history.pushState(null,'','#summary');
 show();buildReport();
 document.body.classList.add('reporting');$('#annual').hidden=false;
 $('#all').classList.remove('on');$('#saved').classList.remove('on');$('#reportBtn').classList.add('on');
 document.title='2026 年度总结 · GS_S';
 if(to)jumpChapter(to);
 else if(hidden){if(reportWidth&&reportWidth!==innerWidth)jumpChapter(reportSection);else{$('#reportScroll').scrollTop=reportOffset;markChapter(reportSection)}}
}
function closeReport(push=false){
 if($('#annual').hidden)return;
 reportOffset=$('#reportScroll').scrollTop;reportWidth=innerWidth;
 $('#annual').hidden=true;document.body.classList.remove('reporting');$('#reportBtn').classList.remove('on');
 $('#all').classList.toggle('on',mode!=='stars');$('#saved').classList.toggle('on',mode==='stars');
 if(active){
  document.title=active.title+' · GS_S';
  if(push)history.pushState(null,'','#'+active.id);
 }
}
function followHash(){
 let v=location.hash.slice(1);
 if(v==='summary'||/^s\d+$/.test(v)){openReport(v==='summary'?null:v,false);return}
 let id=index.has(v)?v:byDay.get(v.slice(1))?.id||posts[0]?.id;
 closeReport();show();
 if(id!==active?.id)openPost(id,0,false);
}
function goCase(k,seq=0){
 const x=byDay.get(k);if(!x)return;
 if(!$('#annual').hidden){masked=false;uncover=false;tab='day'}
 if(mode!=='calendar'||filterValue){setFilter('');viewMode('calendar')}
 if(layout==='read')setLayout(sizeOK()?'compare':'study',false);
 setPane('text');openPost(x.id,seq);
}
function findStock(name){
 if($('#detail').open)$('#detail').close();
 setFilter('');$('#query').value=name;$('#query').dispatchEvent(new Event('input'));
}
on('#returnPost',()=>closeReport(true));on('#backReport',()=>closeReport(true));
on('#reportBtn',()=>openReport());on('#mobileReport',()=>openReport());
document.addEventListener('click',e=>{
 const b=e.target.closest('button,a');if(!b)return;
 const d=b.dataset;
 if(d.layout)setLayout(d.layout);
 if(d.pane)setPane(d.pane);
 if(d.ref)seeComment(Number(d.ref));
 if(d.case){
  e.preventDefault();
  if(b.closest('#sideText'))sideOffset=$('#studyContent').scrollTop;
  else tab='day';
  const ref=b.textContent.match(/#(\d+)/);
  goCase(d.case,ref?Number(ref[1]):0)
 }
 if(d.heading)jumpChapter(d.heading);
 if('expandReport' in d)openReport(sideChapter);
 if(d.chapter){sideChapter=d.chapter;sideOffset=0;renderSideReport()}
 if(d.tab){
  if(tab==='summary')sideOffset=$('#studyContent').scrollTop;
  tab=d.tab;renderStudy();
 }
 if(d.mask){
  if(d.mask==='toggle'){masked=!masked;uncover=false;tab='day'}else uncover=!uncover;
  renderStudy();
 }
 if('detail' in d)detail();
 if('summary' in d)openReport();
 if(d.stock)findStock(d.stock);
});


// A chapter can remain beside the article and thread as the reader follows examples.
function renderSideReport(){
 buildReport();
 const chapters=[['top','导读 · 如何选股，何时买卖'],...study.outline];
 const i=Math.max(0,chapters.findIndex(v=>v[0]===sideChapter));
 const nav=(p,label)=>chapters[p]?'<button data-chapter="'+safe(chapters[p][0])+'">'+label+'</button>':'<span></span>';
 const prior=$('#studyContent');
 html('#studyContent','<div class="sideTools"><select id="sideSelect" aria-label="选择总结章节">'+chapters.map(([id,t])=>'<option value="'+safe(id)+'">'+safe(t)+'</option>').join('')+'</select><button data-expand-report>展开阅读 '+icon('external')+'</button></div><div id="sideText"></div><div class="chapterArrows">'+nav(i-1,'← 上一章')+nav(i+1,'下一章 →')+'</div>');
 const target=$('#sideText');
 if(i===0){
  for(let child of $('#reportBody').children){
   if(child.tagName==='SECTION')break;
   target.append(child.cloneNode(true));
  }
 }else{
  const chapter=document.getElementById(chapters[i][0]);
  for(let child of chapter.children)target.append(child.cloneNode(true));
 }
 const sel=$('#sideSelect');sel.value=sideChapter;
 sel.onchange=()=>{sideChapter=sel.value;sideOffset=0;renderSideReport()};
 prior.scrollTop=sideOffset;
}
$('#studyContent').addEventListener('scroll',()=>{
 if(tab==='summary'&&$('#sideText')&&$('#studyContent').clientHeight)sideOffset=$('#studyContent').scrollTop;
});
