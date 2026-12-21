#Requires -Version 7.0
<#
Build the Windows program in a fresh directory outside the source tree.
Use -Demo to add a small, synthetic database for offline review.
This script never copies or updates the production database.
#>
[CmdletBinding()]
param(
    [Parameter(Mandatory)] [string] $Python,
    [string] $OutputDirectory,
    [string] $StudyPage,
    [switch] $Demo
)
$ErrorActionPreference = 'Stop'
$env:PYTHONUTF8 = '1'
$env:PYTHONDONTWRITEBYTECODE = '1'
$src = Join-Path $PSScriptRoot 'src'
$components = Join-Path $src 'components'
$Python = (Get-Command $Python -CommandType Application -ErrorAction Stop | Select-Object -First 1).Source
& $Python -B -c "import sys, PyInstaller, lxml.html, PIL.Image; assert sys.version_info[:2] == (3,12) and sys.maxsize>2**32, 'Expected CPython 3.12 x64'"
if ($LASTEXITCODE) {throw '请检查 Python 3.12 x64 和 requirements.txt 中的依赖。'}

if (!$OutputDirectory) {
    $OutputDirectory = Join-Path ([System.IO.Path]::GetTempPath()) ('GS_S-build-' + [guid]::NewGuid().ToString('N'))
}
if (Test-Path -LiteralPath $OutputDirectory) {throw '请指定一个不存在的新目录，避免覆盖先前版本。'}
$work = (New-Item -ItemType Directory -Path $OutputDirectory).FullName
$candidate = Join-Path $work 'candidate'
Write-Host "构建目录 $work"

& $Python -B -m unittest discover -s "$PSScriptRoot\tests" -v
if ($LASTEXITCODE) {throw '离线测试失败，已停止打包。'}

$fw = Join-Path $env:WINDIR 'Microsoft.NET\Framework64\v4.0.30319'
$csc = Join-Path $fw 'csc.exe'
$refs = 'UIAutomationClient','UIAutomationTypes','WindowsBase' |
    ForEach-Object { "/reference:$fw\WPF\$_.dll" }
$compileArgs = @(
    '/nologo','/codepage:65001','/target:exe',"/out:$work\WeChatReader.exe",
    '/reference:System.Web.Extensions.dll','/reference:System.Windows.Forms.dll',
    '/reference:System.Drawing.dll',"$components\WeChatReader.cs","$components\ImageCapture.cs"
)
& $csc @refs @compileArgs
if ($LASTEXITCODE) {throw '微信组件编译失败。'}

$studyArgs = @()
if ($StudyPage) {
    $snapshot=Join-Path $work 'study.json'
    & $Python -B "$PSScriptRoot\export_study.py" $StudyPage $snapshot
    if ($LASTEXITCODE) {throw '研究快照生成失败。'}
    $studyArgs=@('--add-data',"$snapshot;.")
}
$buildArgs = @(
    '--noconfirm','--log-level','WARN','--onefile','--name','打开阅读',
    '--specpath',$work,'--distpath',$candidate,'--workpath',"$work\build",
    '--additional-hooks-dir',"$PSScriptRoot\hooks",
    '--add-binary',"$work\WeChatReader.exe;.",
    '--add-data',"$src\reading.html;.",
    '--add-data',"$components\WeChatReader.cs;components",
    '--add-data',"$components\ImageCapture.cs;components",
    '--add-data',"$src\study.css;.",
    '--add-data',"$src\study.js;."
) + $studyArgs + @("$src\launch.py")
& $Python -B -m PyInstaller @buildArgs
if ($LASTEXITCODE) {throw '主程序打包失败。'}
Copy-Item -LiteralPath "$PSScriptRoot\一键更新.cmd.in" -Destination "$candidate\一键更新.cmd"
& $Python -B "$PSScriptRoot\verify_source.py" "$candidate\打开阅读.exe"
if ($LASTEXITCODE) {throw '候选程序携带的代码与源文件不一致。'}
if ($Demo) {
    & $Python -B "$PSScriptRoot\tests\sample.py" $candidate
    if ($LASTEXITCODE) {throw '创建演示库失败。'}
    & "$candidate\打开阅读.exe" --status
    if ($LASTEXITCODE) {throw '候选版无法识别演示库。'}
    & "$candidate\打开阅读.exe" --check
    if ($LASTEXITCODE) {throw '候选版演示库校验失败。'}
    Write-Host '这是演示目录，仅作测试。请勿用演示库覆盖正式库。'
}
Write-Host "已生成 $candidate"
