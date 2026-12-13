@echo off
cd /d "%~dp0"

set "PY=.venv\Scripts\python.exe"
if not exist "%PY%" set "PY=.backend-venv\Scripts\python.exe"
if not exist "%PY%" set "PY=.backend-venv\python.exe"
if not exist "%PY%" (
  echo [ERROR] Python environment not found. Create .venv or .backend-venv first.
  echo Expected: .venv\Scripts\python.exe or .backend-venv\Scripts\python.exe
  pause
  exit /b 1
)

set PYTHONIOENCODING=utf-8
set PYTHONUTF8=1
if not defined DATA_MODE set DATA_MODE=demo

echo Starting hospital management system backend on http://127.0.0.1:18080 ...
echo Keep this window open while using the frontend.
echo.

"%PY%" -m uvicorn src.backend.main:app --host 127.0.0.1 --port 18080 --reload

echo.
echo [ERROR] Backend stopped. Check the messages above.
pause
