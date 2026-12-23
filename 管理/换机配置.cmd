@echo off
chcp 65001 >nul
setlocal
cd /d "%~dp0.."
echo 换机无需导入账号文件。正在检查主库和图片库。
".\展示\打开阅读.exe" --status
if errorlevel 1 goto failed
".\展示\打开阅读.exe" --check
if errorlevel 1 goto failed
echo 数据库已就绪。打开电脑版微信阅读器的 GS_S 文章列表，点击工作台的“01 更新文章”。
pause
exit /b 0
:failed
echo 请检查上面的错误，暂不要开始采集。
pause
exit /b 1
