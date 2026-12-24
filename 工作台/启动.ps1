param([switch]$NoBrowser, [switch]$Stop)
$ErrorActionPreference = "Stop"
$root = Split-Path $PSScriptRoot
Set-Location -LiteralPath $root
$config = Get-Content -LiteralPath 'config.json' -Raw -Encoding UTF8 | ConvertFrom-Json
$url = "http://127.0.0.1:$($config.workbench_port)"
$python = $null
$runtime = Get-AppxPackage 'OpenAI.CodexPrimaryRuntime*' | Select-Object -First 1
$app = Get-AppxPackage 'OpenAI.Codex' | Select-Object -First 1
if ($app) {
    $candidate = Join-Path $app.InstallLocation 'app\resources\codex.exe'
    if (Test-Path -LiteralPath $candidate) { $env:GS_CODEX = $candidate }
}
if ($runtime) {
    $python = Join-Path $runtime.InstallLocation 'dependencies\python\python.exe'
    $env:PATH = (Join-Path $runtime.InstallLocation 'dependencies\native\git\cmd') + ";" + $env:PATH
}
if (!$python -or !(Test-Path -LiteralPath $python)) {
    $dependencies = Join-Path $env:USERPROFILE '.cache\codex-runtimes\codex-primary-runtime\dependencies'
    $python = Join-Path $dependencies 'python\python.exe'
    $gitBin = Join-Path $dependencies 'native\git\cmd'
    if (Test-Path -LiteralPath $gitBin) { $env:PATH = $gitBin + ";" + $env:PATH }
}
if (!$python -or !(Test-Path -LiteralPath $python)) {
    $python = (Get-Command python.exe -ErrorAction SilentlyContinue | Where-Object Source -NotMatch '\\Microsoft\\WindowsApps\\').Source
}
if (!$python) { throw '需要 Codex 内置运行环境或 Python 3.11+ 和 Pillow。' }
$env:PYTHONUTF8 = '1'
$identity = (& $python -B -c "import hashlib,pathlib;print(hashlib.sha256(str(pathlib.Path('工作台/前端').resolve()).encode()).hexdigest()[:16])")
if ($LASTEXITCODE -ne 0) { throw 'Python 启动失败' }
function Test-ResearchConsole {
    try { $result = Invoke-RestMethod -Uri "$url/health" -TimeoutSec 2 -UseBasicParsing }
    catch { return $false }
    if ($result.service -ne 'gs-s-console-v1' -or $result.root -ne $identity) { throw '该端口已被其他服务或项目占用，请检查 config.json。' }
    return $true
}
if ($Stop) {
    if (!(Test-ResearchConsole)) { return }
    $serverId = [int](Get-Content -LiteralPath 'private\workbench\server.pid' -Raw)
    $listener = Get-NetTCPConnection -State Listen -LocalAddress '127.0.0.1' -LocalPort $config.workbench_port
    $process = Get-CimInstance Win32_Process -Filter "ProcessId=$serverId"
    if ($listener.OwningProcess -ne $serverId -or $process.CommandLine -notlike '*工作台\服务端\server.py*') {
        throw '无法核对本项目的服务进程，未停止任何程序。'
    }
    Stop-Process -Id $serverId -ErrorAction Stop
    Write-Output '网页服务已关闭。'
    return
}
if (!(Test-ResearchConsole)) {
    $state = Join-Path $root 'private\workbench'
    [System.IO.Directory]::CreateDirectory($state) | Out-Null
    $log = Join-Path $state 'server.log'
    $proc = Start-Process -FilePath $python -WorkingDirectory $root -ArgumentList '-B "工作台\服务端\server.py"' -WindowStyle Hidden -RedirectStandardError $log -PassThru
    for ($i=0; $i -lt 15; $i++) {
        Start-Sleep -Milliseconds 300
        if (Test-ResearchConsole) { break }
        if ($proc.HasExited) { break }
    }
    if (!(Test-ResearchConsole)) { throw "服务器未就绪，请检查两个端口和日志 $log" }
    if (!$proc.HasExited) { Set-Content -LiteralPath (Join-Path $state 'server.pid') -Value $proc.Id -Encoding ASCII }
}
if (!$NoBrowser) { Start-Process $url }
Write-Output $url
