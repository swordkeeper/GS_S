'use strict';
const { launchBrowser, createClient, fetchDay } = require('./lib/jygs');

const origin = 'https://www.jiuyangongshe.com';
const session = require('./lib/session');

function defaultLogin() {
  return require('node:fs').existsSync(require('node:path').resolve(__dirname, '../../private/jygs/account.cjs'))
    ? signIn : manualLogin;
}

async function query(date, store = session, launch = launchBrowser, read = fetchDay, login = defaultLogin()) {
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
    const manual = !reuse && login === manualLogin;
    const browser = await launch({ headless: !manual }).catch(() => {
      throw Error('无法启动浏览器，请检查 Chrome 或 Edge。');
    });
    const deadline = setTimeout(() => browser.close().catch(() => {}), reuse ? 60000 : 180000);
    try {
      const ctx = await browser.newContext();
      if (reuse) await ctx.addCookies(cookies);
      const page = await ctx.newPage();
      let result;
      await page.goto(origin + '/action', {waitUntil:'domcontentloaded', timeout:30000});
      if (new URL(page.url()).origin !== origin) throw Error('网站地址异常，已停止登录。');
      if (reuse && /\/login(?:[/?#]|$)/i.test(page.url())) {
        throw Object.assign(Error('需要登录'), {code:'JYGS_NO_LOGIN'});
      }
      if (!reuse) await login(page);
      if (new URL(page.url()).origin !== origin) throw Error('网站地址异常，已停止登录。');
      await page.waitForFunction(() => window.$nuxt?.$store?.state &&
        typeof globalThis.nR4xKp7mQa === 'function', null, {timeout:15000});
      result = await read(createClient(ctx, page), date);
      // 仅在目标日接口验证通过后更新登录凭据，绝不传递行情给会话存储。
      try {
        if (!store.save(await ctx.cookies())) result.sessionWarning = true;
      } catch {
        result.sessionWarning = true;
      }
      result.reusedLogin = reuse;
      return result;
    } finally {
      clearTimeout(deadline);
      await browser.close();
    }
  }
}

async function manualLogin(page) {
  const entry = page.getByText('登录注册', {exact:true}).first();
  const phone = page.locator('input[placeholder="请输入手机号"]:visible').first();
  await entry.or(phone).first().waitFor({timeout:15000});
  if (!await phone.isVisible()) await entry.click({timeout:5000});
  await phone.waitFor({timeout:10000});
  await page.waitForFunction(() => {
    const visible = el => el.getClientRects().length > 0;
    return !Array.from(document.querySelectorAll('input[placeholder="请输入手机号"],input[type=password]')).some(visible)
      && !document.body.innerText.includes('登录注册');
  }, null, {timeout:120000}).catch(err => {
    if (err.name === 'TimeoutError') throw Error('登录超时，请重新查询并在两分钟内完成登录。');
    throw err;
  });
  await page.goto(origin + '/action', {waitUntil:'domcontentloaded', timeout:15000});
}

async function signIn(page) {
  let account;
  try {
    account = require('../../private/jygs/account.cjs');
  } catch {
    throw Error('本机未配置韭研公社账号。');
  }
  page.setDefaultTimeout(12000);
  const phone = page.locator('input[placeholder="请输入手机号"]:visible').last();
  const password = page.locator('input[type="password"]:visible').first();
  if (!await phone.isVisible()) {
    await page.getByText('登录注册', {exact:true}).first().click();
  }
  await page.getByText('账号密码登录', {exact:true}).first().click();
  if (new URL(page.url()).origin !== origin) throw Error('网站地址异常，已停止登录。');
  await phone.fill(account.phone);
  await password.fill(account.pass);
  await page.locator('button:visible').filter({hasText:/^\s*登\s*录\s*$/}).last().click();
  await password.waitFor({state:'hidden',timeout:15000}).catch(() => {
    throw Error('自动登录未通过，请检查本机账号或网站验证要求。');
  });
  await page.waitForTimeout(1200);
}

module.exports = { query, signIn, manualLogin };

if (require.main === module) {
  query(process.argv[2]).then(day => console.log(JSON.stringify(day))).catch(err => {
    let error = '查询失败，请检查网络、登录状态或网站接口。';
    if (err.code === 'JYGS_NO_LOGIN') error = '网站未确认自动登录，请检查本机账号或网站验证要求。';
    if (/^(自动登录|本机未配置|网站地址|请选择|无法启动|已取消|登录超时|异动列表|异动分类|分页异常)/.test(err.message)) error = err.message;
    if (/签名种子|nR4xKp7mQa/.test(err.message)) error = '网站查询组件未就绪或已变更，请检查异动页是否正常打开。';
    if (/韭研接口失败/.test(err.message)) error = '韭研公社拒绝了本次查询，请检查账号权限和网站提示。';
    if (/closed/i.test(err.message)) error = '已取消查询。';
    console.log(JSON.stringify({ error }));
    process.exitCode = 1;
  });
}
