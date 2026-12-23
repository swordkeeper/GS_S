'use strict';
const { launchBrowser, createClient, fetchDay } = require('./lib/jygs');

const session = require('./lib/session');

async function query(date, store = session, launch = launchBrowser, read = fetchDay) {
  const today = new Date(Date.now() + 8 * 3600000).toISOString().slice(0, 10);
  const day = new Date(date + 'T00:00:00Z');
  if (!/^\d{4}-\d{2}-\d{2}$/.test(date) || !Number.isFinite(+day) ||
      day.toISOString().slice(0, 10) !== date || date > today || [0, 6].includes(day.getUTCDay())) {
    throw Error('请选择有效的交易日期。');
  }
  const cookies = store.load();
  if (cookies.length) {
    try {
      return await attempt(true);
    } catch (err) {
      if (err.code !== 'JYGS_NO_LOGIN') throw err;
    }
  }
  return attempt(false);

  async function attempt(reuse) {
    const browser = await launch({ headless: reuse }).catch(() => {
      throw Error('无法启动浏览器，请检查 Chrome 或 Edge。');
    });
    const deadline = setTimeout(() => browser.close().catch(() => {}), reuse ? 60000 : 180000);
    try {
      const ctx = await browser.newContext();
      if (reuse) await ctx.addCookies(cookies);
      const page = await ctx.newPage();
      let result;
      if (reuse) {
        await page.goto('https://www.jiuyangongshe.com/action', {waitUntil:'load', timeout:30000});
        if (/\/login(?:[/?#]|$)/i.test(page.url())) {
          throw Object.assign(Error('需要登录'), {code:'JYGS_NO_LOGIN'});
        }
        await page.waitForFunction(() => window.$nuxt?.$store?.state &&
          typeof globalThis.nR4xKp7mQa === 'function', null, {timeout:15000});
        result = await read(createClient(ctx, page), date);
      } else {
        result = await waitForLogin(ctx, page, date, read);
      }
      // 仅在目标日接口验证通过后更新登录凭据，绝不传递行情给会话存储。
      try {
        if (!store.save(await ctx.cookies())) result.sessionWarning = true;
      } catch {
        result.sessionWarning = true;
      }
      return result;
    } finally {
      clearTimeout(deadline);
      await browser.close();
    }
  }
}

// 只在本次查询的临时窗口中显示。登录成功后可直接确认，不依赖 Cookie 名称或值变化。
async function waitForLogin(ctx, page, date, read = fetchDay) {
  const origin = 'https://www.jiuyangongshe.com';
  let ready = false;
  page.on('response', async response => {
    if (response.url() !== 'https://web-api.jiuyangongshe.com/jystock-app/api/v1/action/list') return;
    try {
      const body = await response.json();
      if (String(body.errCode) === '0' && Array.isArray(body.data) && body.data.length) ready = true;
    } catch { /* 页面跳转可能取消请求，仍能手动确认 */ }
  });
  await page.goto(origin + '/action', { waitUntil: 'domcontentloaded', timeout: 45000 });
  const until = Date.now() + 180000;
  let message = '已登录，查询 ' + date;
  while (Date.now() < until) {
    if (page.isClosed()) throw Error('已取消查询。');
    if (new URL(page.url()).origin === origin) {
      const clicked = await page.evaluate(label => {
        if (!document.body) return false;
        let button = document.querySelector('#gs-confirm-login');
        if (!button) {
          button = document.createElement('button');
          button.id = 'gs-confirm-login';
          button.type = 'button';
          button.style.cssText = 'position:fixed;right:24px;bottom:28px;z-index:2147483647;padding:14px 22px;background:#087964;color:white;border:0;border-radius:10px;font:600 16px sans-serif;cursor:pointer;box-shadow:0 4px 20px #0003';
          button.onclick = event => {
            if (event.isTrusted) button.dataset.confirmed = 'yes';
          };
          document.body.append(button);
        }
        const ok = button.dataset.confirmed === 'yes';
        delete button.dataset.confirmed;
        button.textContent = ok ? '正在查询…' : 'GS_S · ' + label;
        return ok;
      }, message).catch(() => false);
      if (clicked || ready) {
        ready = false;
        try {
          return await read(createClient(ctx, page), date);
        } catch (err) {
          if (/context was destroyed|navigation/i.test(err.message)) {
            ready = true;
          } else if (err.code === 'JYGS_NO_LOGIN') {
            ready = false;
            if (clicked) message = '网站未确认登录，登录后点此重试';
          } else {
            throw err;
          }
        }
      }
    }
    await page.waitForTimeout(400);
  }
  throw Error('登录超时，请登录后点弹窗右下角的绿色查询按钮。');
}

module.exports = { query, waitForLogin };

if (require.main === module) {
  query(process.argv[2]).then(day => console.log(JSON.stringify(day))).catch(err => {
    let error = '查询失败，请检查网络、登录状态或网站接口。';
    if (err.code === 'JYGS_NO_LOGIN') error = '网站未确认登录，请重新查询并完成登录。';
    if (/^(请选择|无法启动|已取消|登录超时|异动列表|异动分类|分页异常)/.test(err.message)) error = err.message;
    if (/签名种子|nR4xKp7mQa/.test(err.message)) error = '网站查询组件未就绪或已变更，请检查异动页是否正常打开。';
    if (/韭研接口失败/.test(err.message)) error = '韭研公社拒绝了本次查询，请检查账号权限和网站提示。';
    if (/closed/i.test(err.message)) error = '已取消查询。';
    console.log(JSON.stringify({ error }));
    process.exitCode = 1;
  });
}
