'use strict';
const fs = require('node:fs');
const path = require('node:path');
const { spawnSync } = require('node:child_process');

const file = path.resolve(__dirname, '../../../private/jygs/session.bin');

// 只通过匿名管道传递数据。密钥由 Windows 当前用户管理。
function transform(bytes, decrypt) {
  const method = decrypt ? 'Unprotect' : 'Protect';
  const script = [
    "$ErrorActionPreference = 'Stop'",
    'Add-Type -AssemblyName System.Security',
    '$inputBytes = [Convert]::FromBase64String([Console]::In.ReadToEnd())',
    '$outputBytes = [Security.Cryptography.ProtectedData]::' + method +
      '($inputBytes,$null,[Security.Cryptography.DataProtectionScope]::CurrentUser)',
    '[Console]::Write([Convert]::ToBase64String($outputBytes))'
  ].join('; ');
  const exe = path.join(process.env.SystemRoot, 'System32/WindowsPowerShell/v1.0/powershell.exe');
  const res = spawnSync(exe, ['-NoProfile', '-NonInteractive', '-Command', script], {
    input: bytes.toString('base64'), encoding: 'utf8', windowsHide: true, timeout: 10000
  });
  if (res.status !== 0 || !res.stdout) throw Error('Windows 无法处理登录状态');
  return Buffer.from(res.stdout, 'base64');
}

function siteCookies(cookies) {
  return cookies.filter(c => /(^|\.)jiuyangongshe\.com$/i.test(c.domain) &&
    (c.expires === -1 || c.expires > Date.now() / 1000));
}

function load(filename = file) {
  try {
    return siteCookies(JSON.parse(transform(fs.readFileSync(filename), true).toString('utf8')));
  } catch {
    return [];
  }
}

function save(cookies, filename = file) {
  const selected = siteCookies(cookies);
  if (!selected.length) return false;
  const encrypted = transform(Buffer.from(JSON.stringify(selected)), false);
  fs.mkdirSync(path.dirname(filename), {recursive:true});
  const temp = filename + '.' + process.pid + '.tmp';
  try {
    fs.writeFileSync(temp, encrypted);
    fs.renameSync(temp, filename);
  } finally {
    fs.rmSync(temp, {force:true});
  }
  return true;
}

module.exports = { load, save };
