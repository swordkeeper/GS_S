'use strict';
const { chromium } = require('playwright');
const BASE = 'https://web-api.jiuyangongshe.com/jystock-app/api/v1';

function browserCandidates() {
  if (process.env.JYGS_BROWSER) return [process.env.JYGS_BROWSER, null];
  return ['chrome', 'msedge', null];
}

async function launchBrowser({ headless = true } = {}) {
  let lastErr = null;
  for (const ch of browserCandidates()) {
    const cfg = { headless };
    if (ch) cfg.channel = ch;
    try {
      return await chromium.launch(cfg);
    } catch (e) { lastErr = e; }
  }
  throw lastErr || new Error('无法启动浏览器');
}

function createClient(ctx, page) {
  // 页面内置签名函数：全局名为混淆串，取 store.state 里的 seed（含 serverTime 的那个对象）
  const sig = () => page.evaluate(() => {
    const st = window.$nuxt && window.$nuxt.$store && window.$nuxt.$store.state;
    let seed = st && st.mQ7vL2xR9a;
    if (!seed && st) {
      for (const k of Object.keys(st)) {
        const v = st[k];
        if (v && typeof v === 'object' && v.serverTime) { seed = v; break; }
      }
    }
    if (!seed) throw new Error('未找到签名种子');
    const s = globalThis.nR4xKp7mQa(seed, Number(seed.serverTime) * 1000);
    return { timestamp: String(s.timestamp), token: String(s.token) };
  });

  async function call(url, body) {
    const s = await sig();
    const r = await ctx.request.post(BASE + url, {
      headers: { 'Content-Type': 'application/json', platform: '3', timestamp: s.timestamp, token: s.token },
      data: body || {},
    });
    if (r.status() === 401) throw Object.assign(Error('需要登录'), {code:'JYGS_NO_LOGIN'});
    let j;
    try { j = await r.json(); } catch (e) {
      throw new Error('韭研接口返回非 JSON：' + r.status());
    }
    if (j.errCode !== '0' && j.errCode !== 0) {
      const e = new Error(`韭研接口失败 ${url} errCode=${j.errCode} ${j.msg || ''}`);
      if (/登录|token|失效/.test(String(j.msg || ''))) e.code = 'JYGS_NO_LOGIN';
      throw e;
    }
    return j.data;
  }

  return { call };
}

// 抓一天 -> { date, groups:[{id,name,count,reason}], stocks:[...] }
async function fetchDay(sess, date) {
  const g = await sess.call('/action/field', { date, pc: 1 });
  if (!Array.isArray(g)) throw new Error('异动分类格式异常');
  const groups = g
    .filter((x) => x.action_field_id && !['简图', '全部'].includes(x.name))
    .map((x) => ({ id: x.action_field_id, name: x.name, count: +x.count || 0, reason: x.reason || '' }));

  let raw = [];
  for (let start = 1; start <= 10001; start += 200) {
    const l = await sess.call('/action/list', {
      action_field_id: 'all,' + date, pc: 1, start, limit: 200,
      sort_price: 0, sort_range: 0, sort_time: 0,
    });
    if (!Array.isArray(l)) throw new Error('异动列表格式异常');
    if (start === 10001 && l.length) throw new Error('分页异常，无法确认数据完整性');
    raw = raw.concat(l);
    if (l.length < 200) break;
  }

  const gname = Object.create(null);
  for (const x of groups) gname[x.id] = x.name;

  const stocks = raw.map((s) => {
    const ai = (s.article && s.article.action_info) || {};
    // 接口里 price / shares_range 是放大 100 倍的整数（340=3.40元、1003=10.03%）
    const price = ai.price != null && ai.price !== '' ? ai.price / 100 : null;
    const zdf = ai.shares_range != null && ai.shares_range !== '' ? ai.shares_range / 100 : null;
    return {
      code: String(s.code || '').replace(/^(sh|sz|bj)/, ''),
      name: s.name || (s.article && s.article.stock_name) || '',
      group: gname[ai.action_field_id] || '未分类',
      price: price == null ? '' : price.toFixed(2),
      zdf: zdf == null ? '' : zdf.toFixed(2),
      time: ai.time || '',
      num: ai.num || '',
      articleId: (s.article && s.article.article_id) || '',
      expound: String(ai.expound || '').trim(),
    };
  });

  const missing = stocks.filter(s => s.group === '未分类').length;
  if (missing) groups.push({ name: '未分类', count: missing, reason: '' });
  return { date, groups, stocks, source: '韭研公社·异动', fetchedAt: new Date().toISOString() };
}


module.exports = { launchBrowser, createClient, fetchDay };
