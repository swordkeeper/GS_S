'use strict';
const { launchBrowser, createClient, fetchDay } = require('./lib/jygs');

async function query(date) {
  const today = new Date(Date.now() + 8 * 3600000).toISOString().slice(0, 10);
  const day = new Date(date + 'T00:00:00Z');
  if (!/^\d{4}-\d{2}-\d{2}$/.test(date) || !Number.isFinite(+day) ||
      day.toISOString().slice(0, 10) !== date || date > today || [0, 6].includes(day.getUTCDay())) {
    throw Error('请选择有效的交易日期。');
  }
  const browser = await launchBrowser({ headless: false }).catch(() => {
    throw Error('无法启动浏览器，请检查 Chrome 或 Edge。');
  });
  const deadline = setTimeout(() => browser.close().catch(() => {}), 245000);
  try {
    const ctx = await browser.newContext();
    const page = await ctx.newPage();
    await page.goto('https://www.jiuyangongshe.com/action', { waitUntil: 'domcontentloaded', timeout: 45000 });
    const until = Date.now() + 180000;
    let rejected;
    while (Date.now() < until) {
      if (page.isClosed()) throw Error('已取消查询。');
      const cookies = await ctx.cookies('https://web-api.jiuyangongshe.com/jystock-app/api/v1/action/field');
      const session = cookies.find(c => c.name === 'SESSION')?.value;
      if (session && session !== rejected) {
        await page.waitForFunction(() => window.$nuxt?.$store?.state && typeof globalThis.nR4xKp7mQa === 'function',
          null, { timeout: 15000 });
        try {
          return await fetchDay(createClient(ctx, page), date);
        } catch (err) {
          // 访客也可能收到会话标识，仅在登录后标识发生变化时再试。
          if (err.code !== 'JYGS_NO_LOGIN') throw err;
          rejected = session;
        }
      }
      await page.waitForTimeout(800);
    }
    throw Error('登录超时，请重新查询。');
  } finally {
    clearTimeout(deadline);
    await browser.close();
  }
}

if (require.main === module) {
  query(process.argv[2]).then(day => console.log(JSON.stringify(day))).catch(err => {
    let error = '查询失败，请检查网络、登录状态或网站接口。';
    if (err.code === 'JYGS_NO_LOGIN') error = '网站未确认登录，请重新查询并完成登录。';
    if (/^(请选择|无法启动|已取消|登录超时|异动列表|异动分类|分页异常)/.test(err.message)) error = err.message;
    if (/closed/i.test(err.message)) error = '已取消查询。';
    console.log(JSON.stringify({ error }));
    process.exitCode = 1;
  });
}
