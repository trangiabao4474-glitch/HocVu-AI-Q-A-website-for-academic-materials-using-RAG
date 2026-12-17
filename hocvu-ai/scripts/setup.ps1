#Requires -Version 5.1
$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
$python = Join-Path $root 'backend\.venv\Scripts\python.exe'
Push-Location $root
try {
    foreach ($command in 'node.exe','npm.cmd') {
        if (-not (Get-Command $command -ErrorAction SilentlyContinue)) { throw "Missing $command. Install Node.js 20+ with npm." }
    }
    if ([int](& node.exe -p "process.versions.node.split('.')[0]") -lt 20) { throw 'Node.js 20+ is required.' }
    node.exe --version
    npm.cmd --version
    if (-not (Test-Path -LiteralPath $python)) {
        $localPython = Join-Path $root '.cache\cpython311\tools\python.exe'
        if (Test-Path -LiteralPath $localPython) {
            & $localPython -m venv backend\.venv
        } elseif (Get-Command py.exe -ErrorAction SilentlyContinue) {
            & py.exe -3.11 -m venv backend\.venv
        } elseif (Get-Command python.exe -ErrorAction SilentlyContinue) {
            & python.exe -c "import sys;sys.exit(sys.version_info[:2] != (3,11))"
            if ($LASTEXITCODE -ne 0) { throw 'Install Python 3.11 x64 first.' }
            & python.exe -m venv backend\.venv
        } else { throw 'Install Python 3.11 x64 first.' }
        if ($LASTEXITCODE -ne 0) { throw 'Could not create the Python 3.11 environment.' }
    }
    & $python -c "import sys;print(sys.version);sys.exit(sys.version_info[:2] != (3,11) or sys.prefix==sys.base_prefix)"
    if ($LASTEXITCODE -ne 0) { throw 'Expected a Python 3.11 virtual environment in backend\.venv.' }
    & $python -m pip install --disable-pip-version-check -r backend\requirements-dev.txt
    if ($LASTEXITCODE -ne 0) { throw 'Python dependency installation failed.' }
    & $python -m pip check
    if ($LASTEXITCODE -ne 0) { throw 'Python dependency check failed.' }
    if (-not (Test-Path -LiteralPath '.env')) { Copy-Item -LiteralPath '.env.example' -Destination '.env' }
    & npm.cmd --prefix frontend install --no-audit --no-fund
    if ($LASTEXITCODE -ne 0) { throw 'Frontend installation failed.' }
    Push-Location backend
    try {
        & $python -c "import asyncio,httpx; from app.config import Settings; from app.services.ollama_client import Ollama; c=Settings(); print('Backend', c.backend_host, c.backend_port); status=asyncio.run(Ollama(c,httpx.AsyncClient(trust_env=False)).status()); print('Ollama:',status.reason,'version:',status.version,'model:',status.model_name); print('Run: ollama pull '+c.ollama_model if status.reason=='missing_model' else 'Ollama is optional.')"
        if ($LASTEXITCODE -ne 0) { throw 'Invalid settings.' }
        & $python -c "from app.config import Settings; from app.services.embedding_service import Embeddings; service=Embeddings(Settings()); service.load(); print('E5:',service.status.status,service.status.device)"
        if ($LASTEXITCODE -ne 0) { throw 'Could not initialize Python ML libraries.' }
    } finally { Pop-Location }
    Write-Host 'Ready. Run .\scripts\start.ps1'
} finally { Pop-Location }
