'use strict';
const $ = id => document.getElementById(id);
let token, day, theme = '', pending;

function node(tag, text, cls = '') {
  const el = document.createElement(tag);
  el.textContent = text;
  el.className = cls;
  return el;
}

function reset(title = '选择日期，查看当天异动', hint = '首次查询如弹出韭研公社窗口，请在两分钟内登录。以后会优先复用登录状态。') {
  $('sessionWarning').hidden = true;
  day = null;
  theme = '';
  $('search').value = '';
  $('st').checked = false;
  for (const id of ['themes', 'rows', 'reason', 'stats', 'count', 'loginStatus']) $(id).replaceChildren();
  $('results').hidden = true;
  $('blank').hidden = false;
  $('title').textContent = title;
  $('hint').textContent = hint;
}

function item(s) {
  const row = node('section', '', 'item');
  const line = node('div', '', 'stock');
  const name = node(s.articleId ? 'a' : 'b', s.name);
  if (s.articleId) {
    name.href = 'https://www.jiuyangongshe.com/a/' + encodeURIComponent(s.articleId);
    name.rel = 'noopener noreferrer';
    name.target = '_blank';
  }
  line.append(name, node('small', s.code), node('em', s.group));
  if (s.num) line.append(node('span', s.num));
  if (s.time) line.append(node('small', '涨停 ' + s.time));
  line.append(node('strong', s.price || '—'));
  if (s.zdf !== '') line.append(node('b', (s.zdf > 0 ? '+' : '') + s.zdf + '%',
    s.zdf > 0 ? 'up' : s.zdf < 0 ? 'down' : ''));
  row.append(line, node('p', s.expound || '暂无解析'));
  return row;
}

function filter() {
  if (!day) return;
  const q = $('search').value.trim().toLowerCase();
  const stocks = day.stocks.filter(s =>
    (!$('st').checked || !/ST|退市|退$/i.test(s.name + ' ' + s.group) && !s.name.endsWith('退')) &&
    [s.name, s.code, s.expound, s.group].some(v => v.toLowerCase().includes(q)));
  const counts = new Map();
  for (const s of stocks) counts.set(s.group, (counts.get(s.group) || 0) + 1);
  const buttons = [...counts].sort((a,b) => b[1] - a[1]);
  if (theme && !counts.has(theme)) theme = '';
  buttons.unshift(['', stocks.length]);
  $('themes').replaceChildren(...buttons.map(([key, count]) => {
    const b = node('button', key || '全部题材');
    b.append(node('small', count));
    b.setAttribute('aria-pressed', String(theme === key));
    b.onclick = () => { theme = key; filter(); $('results').scrollIntoView(); };
    return b;
  }));
  const reason = day.groups.find(g => g.name === theme)?.reason;
  $('reason').hidden = !reason;
  $('reason').textContent = reason || '';
  const shown = stocks.filter(s => !theme || s.group === theme);
  $('count').textContent = shown.length + ' 条';
  $('rows').replaceChildren(...(shown.length ? shown.map(item) : [node('p', '没有匹配的个股，请调整筛选条件。', 'item')]));
}

async function run() {
  if (pending || !$('date').reportValidity()) return;
  const date = $('date').value;
  const request = pending = new AbortController();
  $('go').disabled = $('date').disabled = true;
  reset('正在查询 ' + date, '正在连接韭研公社。如弹出官网窗口，请在两分钟内登录，完成后窗口会自动关闭。');
  try {
    const res = await fetch('/api/jygs', {
      method: 'POST', headers: {'Content-Type':'application/json', 'X-GS-Token':token},
      body: JSON.stringify({date}), signal: request.signal, cache: 'no-store'
    });
    const result = await res.json();
    if (request.signal.aborted) return;
    if (!res.ok) return reset('未能获取异动', result.error);
    if (!result.stocks.length) return reset(date + ' 暂无异动', '可能是休市日，或当天数据尚未发布。');
    $('sessionWarning').hidden = !result.sessionWarning;
    day = result;
    $('loginStatus').textContent = result.reusedLogin ? '已复用登录' : '已登录';
    $('stats').textContent = date + ' · ' + new Set(day.stocks.map(s => s.group)).size + ' 个题材 · ' + day.stocks.length + ' 条异动';
    filter();
    $('blank').hidden = true;
    $('results').hidden = false;
  } catch {
    if (!request.signal.aborted) reset('查询中断', '请检查工作台服务后重新查询。');
  } finally {
    pending = null;
    $('go').disabled = $('date').disabled = false;
  }
}

$('go').onclick = run;
$('date').oninput = $('clear').onclick = () => reset();
$('search').oninput = $('st').onchange = filter;
window.addEventListener('pagehide', () => { pending?.abort(); reset(); });
fetch('/api/jygs', {cache:'no-store'}).then(r => r.json()).then(info => {
  token = info.token;
  $('date').max = $('date').value = info.today;
  $('go').disabled = false;
}).catch(() => reset('无法连接工作台', '请重新打开工作台。'));
