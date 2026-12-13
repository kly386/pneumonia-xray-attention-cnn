@echo off
cd /d "%~dp0frontend"

if not exist "node_modules" (
  echo [ERROR] frontend\node_modules not found.
  echo Run "npm install" in the frontend folder first.
  pause
  exit /b 1
)

echo Starting frontend on http://127.0.0.1:15173 ...
echo Keep this window open while using the system.
echo.

call npm run dev

echo.
echo [ERROR] Frontend stopped. Check the messages above.
pause
