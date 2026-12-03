@echo off
setlocal
cd /d "%~dp0"
chcp 65001 >nul
set PYTHONUTF8=1
if not exist ".venv\Scripts\python.exe" (
  echo Please run setup.cmd once before launching the application.
  pause
  exit /b 1
)
".venv\Scripts\python.exe" -c "import fastapi, uvicorn" >nul 2>&1
if errorlevel 1 (
  echo Dependencies are missing. Please run setup.cmd again.
  pause
  exit /b 1
)
echo Opening http://127.0.0.1:8501 - press Ctrl+C to stop.
if not exist "frontend\dist\index.html" (
  echo The web interface has not been built. Run setup.cmd first.
  pause
  exit /b 1
)
if /i "%~1"=="--no-browser" (
  ".venv\Scripts\python.exe" -m webapp
) else (
  ".venv\Scripts\python.exe" -m webapp --open
)
if errorlevel 1 pause
