$ErrorActionPreference = 'Stop'
Set-Location $PSScriptRoot

$python = Join-Path $PSScriptRoot '.backend-venv\Scripts\python.exe'
if (-not (Test-Path -LiteralPath $python)) {
    $python = Join-Path $PSScriptRoot '.backend-venv\python.exe'
}
if (-not (Test-Path -LiteralPath $python)) {
    throw 'Backend environment not found. Create .backend-venv and install requirements.txt first.'
}

$env:PYTHONIOENCODING = 'utf-8'
# 示例模式默认开启；在外部先设置 $env:DATA_MODE = 'formal' 可切换到正式模式。
if (-not $env:DATA_MODE) {
    $env:DATA_MODE = 'demo'
}
& $python -m uvicorn src.backend.main:app --host 127.0.0.1 --port 18080 --reload