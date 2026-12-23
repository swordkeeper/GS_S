@echo off
setlocal
chcp 65001 >nul
cd /d "%~dp0"
echo 请先在电脑版微信阅读器的第一个标签打开GS_S 公众号文章列表。
echo 程序从原库核对公众号，识别成功后更新文章、留言及图片。
"%~dp0打开阅读.exe" --update
"%~dp0打开阅读.exe" --check
echo.
pause
