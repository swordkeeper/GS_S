'use strict';
const test = require('node:test');
const assert = require('node:assert/strict');
const { fetchDay, launchBrowser } = require('./lib/jygs');
const { query, manualLogin } = require('./query');

test('未配置账号时打开登录窗口，完成登录后返回异动页', async t => {
  const browser = await launchBrowser();
  t.after(() => browser.close());
  const ctx = await browser.newContext();
  let visits = 0;
  await ctx.route('**/*', route => route.fulfill({contentType:'text/html; charset=utf-8',
    body: ++visits === 1 ? `<button onclick="this.remove();document.querySelector('input').hidden=false">登录注册</button>
      <input hidden placeholder="请输入手机号">` :
      '<script>window.$nuxt={$store:{state:{}}};window.nR4xKp7mQa=()=>{}</script>'}));
  const launch = async ({headless}) => {
    assert.equal(headless, false);
    return {newContext: async () => ctx, close: () => browser.close()};
  };
  const simulate = async () => {
    const page = await ctx.waitForEvent('page');
    await page.locator('input:visible').waitFor();
    await page.evaluate(() => setTimeout(() => document.body.textContent = '登录成功', 300));
  };
  const [, result] = await Promise.all([simulate(), query('2026-01-05',
    {load:()=>[],save:()=>true}, launch, async (_, date) => ({date}), manualLogin)]);
  assert.equal(result.date, '2026-01-05');
  assert.equal(visits, 2);
});

test('Windows 加密会话可跨日期复用，过期后才重新登录', async t => {
  const fs = require('node:fs');
  const path = require('node:path');
  const session = require('./lib/session');
  const dir = fs.mkdtempSync(path.join(require('node:os').tmpdir(), 'gs-jygs-'));
  t.after(() => fs.rmSync(dir, {recursive:true, force:true}));
  const file = path.join(dir, 'session.bin');
  const store = {load: () => session.load(file), save: cookies => session.save(cookies, file)};
  const modes = [], dates = [];
  const launch = async ({headless}) => {
    assert.equal(headless, true);
    const browser = await launchBrowser();
    const ctx = await browser.newContext();
    await ctx.route('**/*', route => route.fulfill({contentType:'text/html',
      body:'<body>模拟网站<script>window.$nuxt={$store:{state:{}}};window.nR4xKp7mQa=()=>{}</script></body>'}));
    return { newContext: async () => ctx, close: () => browser.close() };
  };
  let logins = 0;
  const login = async page => {
    logins++;
    await page.context().addCookies(['.jiuyangongshe.com','example.org'].map(domain => ({
      domain, name:'SESSION', value:'test-session-value', path:'/'
    })));
  };
  const read = async (_, date) => {
    dates.push(date);
    if (dates.length === 3) throw Object.assign(Error(), {code:'JYGS_NO_LOGIN'});
    return {date, stocks:[{name:'模拟数据'}]};
  };
  for (const date of ['2026-01-05','2026-01-06','2026-01-07']) {
    const data = await query(date, store, launch, read, login);
    modes.push(data.reusedLogin);
    assert.deepEqual(store.load().map(c => c.domain), ['.jiuyangongshe.com']);
    assert.equal(data.date, date);
    assert.equal(data.sessionWarning, undefined);
    assert.equal(fs.readFileSync(file).includes('test-session-value'), false);
  }
  assert.equal(logins, 2);
  assert.deepEqual(modes, [false,true,false]);
  assert.deepEqual(dates, ['2026-01-05','2026-01-06','2026-01-07','2026-01-07']);
  assert.deepEqual(fs.readdirSync(dir), ['session.bin']);
});

test('指定日期分页、分类与数值换算', async () => {
  const date = '2026-01-05';
  const pages = [];
  const day = await fetchDay({ async call(url, body) {
    if (url === '/action/field') {
      assert.equal(body.date, date);
      return [{action_field_id: 'a', name: '测试'}];
    }
    assert.equal(body.action_field_id, 'all,' + date);
    pages.push(body.start);
    return Array.from({length: body.start === 1 ? 200 : 1}, (_, i) => ({
      code: 'sz' + String(body.start + i).padStart(6, '0'),
      article: {action_info: {action_field_id:'a', price:340, shares_range:-123}}
    }));
  }}, date);
  assert.deepEqual(pages, [1, 201]);
  assert.equal(day.stocks.length, 201);
  assert.equal(day.stocks[0].code, '000001');
  assert.equal(day.stocks[0].group, '测试');
  assert.equal(day.stocks[0].zdf, '-1.23');
  assert.equal(day.stocks[0].price, '3.40');
});

test('空数据与接口错误分开处理', async () => {
  const empty = await fetchDay({call: async () => []}, '2026-01-05');
  assert.equal(empty.stocks.length, 0);
  await assert.rejects(fetchDay({call: async () => ({})}, '2026-01-05'), /格式异常/);
});

test('模拟单日查询，页面无自动请求或结果缓存', async t => {
  const browser = await launchBrowser();
  t.after(() => browser.close());
  const page = await browser.newPage();
  const errors = [];
  page.on('pageerror', e => errors.push(e.message));
  let hits = 0;
  const files = { '/jygs':'index.html', '/jygs.css':'page.css', '/jygs.js':'page.js' };
  await page.route('**/*', route => {
    const req = route.request();
    const path = new URL(req.url()).pathname;
    if (files[path]) return route.fulfill({path:require('node:path').join(__dirname, files[path])});
    if (path !== '/api/jygs') return route.abort();
    if (req.method() === 'GET') return route.fulfill({json:{today:'2026-01-05',token:'test'}});
    hits++;
    assert.equal(req.postDataJSON().date, '2026-01-05');
    return route.fulfill({json:{date:'2026-01-05',groups:[],stocks:[
      {name:'甲',code:'000001',group:'题材一',expound:'<b>原因</b>',zdf:'1.00'},
      {name:'ST乙',code:'000002',group:'题材二',expound:'示例',zdf:'-2.00'}
    ]}});
  });
  await page.goto('http://localhost/jygs');
  await page.waitForSelector('#go:enabled');
  assert.equal(hits, 0);
  for (const width of [1280, 375]) {
    await page.setViewportSize({width,height:800});
    await page.click('#go');
    await page.waitForSelector('.item');
    assert.equal(await page.locator('.item').count(), 2);
    assert.equal(await page.locator('.item p').first().innerText(), '<b>原因</b>');
    assert.equal(await page.evaluate(() => document.documentElement.scrollWidth), width);
    await page.check('#st');
    assert.equal(await page.locator('.item').count(), 1);
    await page.fill('#search','000002');
    assert.equal(await page.locator('.stock').count(), 0);
    await page.fill('#date','2025-12-31');
    assert.equal(await page.locator('.item').count(), 0);
    await page.reload();
    await page.waitForSelector('#go:enabled');
    assert.equal(await page.locator('.item').count(), 0);
  }
  assert.equal(hits, 2);
  assert.deepEqual(errors, []);
});
