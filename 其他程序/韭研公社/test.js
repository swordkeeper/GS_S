'use strict';
const test = require('node:test');
const assert = require('node:assert/strict');
const { fetchDay, launchBrowser } = require('./lib/jygs');
const { waitForLogin } = require('./query');

test('登录标识未变化时，手动确认可以重试并取回原日期', async t => {
  const browser = await launchBrowser();
  t.after(() => browser.close());
  const page = await browser.newPage();
  await page.route('**/*', r => r.fulfill({contentType:'text/html',body:'<body>模拟登录</body>'}));
  let calls = 0;
  const result = waitForLogin(page.context(), page, '2026-01-05', async (_, date) => {
    if (++calls === 1) throw Object.assign(Error(), {code:'JYGS_NO_LOGIN'});
    return date;
  });
  await page.getByText('已登录，查询').click({timeout:4000});
  await page.getByText('登录后点此重试').click({timeout:4000});
  assert.equal(await result, '2026-01-05');
  assert.equal(calls, 2);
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
