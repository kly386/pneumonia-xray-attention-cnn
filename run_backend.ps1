$ErrorActionPreference = 'Stop'
Set-Location $PSScriptRoot

# 优先使用 .venv，其次兼容旧的 .backend-venv 环境。
$candidates = @(
    (Join-Path $PSScriptRoot '.venv\Scripts\python.exe'),
    (Join-Path $PSScriptRoot '.backend-venv\python.exe'),
    (Join-Path $PSScriptRoot '.backend-venv\Scripts\python.exe')
)
$python = $candidates | Where-Object { Test-Path -LiteralPath $_ } | Select-Object -First 1
if (-not $python) {
    throw 'Backend environment not found. Create .venv (or .backend-venv) and install requirements.txt first.'
}

$env:PYTHONIOENCODING = 'utf-8'
# 示例模式默认开启；在外部先设置 $env:DATA_MODE = 'formal' 可切换到正式模式。
if (-not $env:DATA_MODE) {
    $env:DATA_MODE = 'demo'
}
& $python -m uvicorn src.backend.main:app --host 127.0.0.1 --port 18080 --reload