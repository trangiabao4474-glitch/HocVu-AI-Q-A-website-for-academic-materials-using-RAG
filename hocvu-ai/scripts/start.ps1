#Requires -Version 5.1
$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
$backend = Join-Path $root 'backend'
$frontend = Join-Path $root 'frontend'
$python = Join-Path $backend '.venv\Scripts\python.exe'
$vite = Join-Path $frontend 'node_modules\vite\bin\vite.js'
if (-not (Test-Path -LiteralPath $python) -or -not (Test-Path -LiteralPath $vite)) {
    throw 'Run .\scripts\setup.ps1 first.'
}
$children = @()
Push-Location $backend
try {
    $cfg = & $python -c "from app.config import Settings; c=Settings(); print(c.backend_host); print(c.backend_port); print(c.frontend_url)"
    if ($LASTEXITCODE -ne 0) { throw 'Invalid backend configuration.' }
    $apiUrl = "http://$($cfg[0]):$($cfg[1])"
    $ui = [Uri]$cfg[2]
    $ports = [Net.NetworkInformation.IPGlobalProperties]::GetIPGlobalProperties().GetActiveTcpListeners().Port
    foreach ($port in [int]$cfg[1],$ui.Port) {
        if ($ports -contains $port) { throw "Port $port is already in use. Existing processes were left untouched." }
    }
    $logs = Join-Path $root '.cache'
    New-Item -ItemType Directory -Path $logs -Force | Out-Null
    $children += Start-Process -FilePath $python -ArgumentList '-m','app.main' -WorkingDirectory $backend -WindowStyle Hidden -PassThru -RedirectStandardOutput "$logs\api.log" -RedirectStandardError "$logs\api-error.log"
    $children += Start-Process -FilePath (Get-Command node.exe).Source -ArgumentList 'node_modules/vite/bin/vite.js','--port',$ui.Port,'--strictPort','--host',$ui.Host -WorkingDirectory $frontend -WindowStyle Hidden -PassThru -RedirectStandardOutput "$logs\vite.log" -RedirectStandardError "$logs\vite-error.log"
    Write-Host "Web $ui | API $apiUrl | Swagger $apiUrl/docs"
    Write-Host 'Press Ctrl+C to stop both servers. Logs are under .cache/.'
    while ($true) {
        foreach ($child in $children) {
            if ($child.HasExited) { throw "Server stopped (exit $($child.ExitCode)). Check .cache/*-error.log." }
        }
        Start-Sleep -Milliseconds 500
    }
} finally {
    foreach ($child in $children) {
        if (-not $child.HasExited) {
            & taskkill.exe /PID $child.Id /T /F | Out-Null
        }
        $child.Dispose()
    }
    Pop-Location
}
