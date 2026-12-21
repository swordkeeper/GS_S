@echo off
setlocal
chcp 65001 >nul
cd /d "%~dp0"
echo 请先在电脑版微信阅读器的第一个标签打开已配置的公众号文章列表。
echo 程序将自动采集新文章、留言及图片，直接写入阅读库。
"%~dp0打开阅读.exe" --update
echo.
pause
