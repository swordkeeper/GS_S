@echo off
chcp 65001 >nul
setlocal
cd /d "%~dp0.."
echo 当前项目位置：%CD%
echo 未配置采集时，请选择从原电脑带来的 target.json，取消可跳过。
powershell.exe -NoProfile -Command "$ErrorActionPreference='Stop'; $cfg=Get-Content -Encoding UTF8 -Raw -LiteralPath config.json | ConvertFrom-Json; if($cfg.profile -ne 'private/target.json'){throw '请先检查 config.json 的 profile 路径'}; $dst=Join-Path (Get-Location) $cfg.profile; $userfile=Join-Path $HOME '.gs_s/target.json'; if((Test-Path -LiteralPath $dst) -or (Test-Path -LiteralPath $userfile)){Write-Host '已找到本机配置，保留原文件。'}else{Add-Type -AssemblyName System.Windows.Forms; $picker=New-Object System.Windows.Forms.OpenFileDialog; $picker.Filter='JSON|*.json'; if($picker.ShowDialog() -eq 'OK'){ $v=Get-Content -LiteralPath $picker.FileName -Raw -Encoding UTF8 | ConvertFrom-Json; if(!$v.name -or !$v.biz -or !$v.gh){throw '配置缺少账号信息'}; [IO.Directory]::CreateDirectory((Split-Path $dst)) | Out-Null; [IO.File]::Copy($picker.FileName,$dst,$false); Write-Host '已导入本机私有配置。'}}"
if errorlevel 1 goto failed
git lfs install --local
if errorlevel 1 goto failed
git lfs pull
if errorlevel 1 goto failed
".\展示\打开阅读.exe" --status
if errorlevel 1 goto failed
echo 数据库已就绪。需要本机接管日程时，在 Codex 打开项目并说“请阅读这个项目”。
pause
exit /b 0
:failed
echo 请检查上面的错误，暂不要开始采集。
pause
exit /b 1