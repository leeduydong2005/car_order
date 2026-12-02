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
".venv\Scripts\python.exe" -c "import streamlit, altair" >nul 2>&1
if errorlevel 1 (
  echo Dependencies are missing. Please run setup.cmd again.
  pause
  exit /b 1
)
echo Opening http://127.0.0.1:8501 - press Ctrl+C to stop.
".venv\Scripts\python.exe" -m streamlit run app.py --server.headless false --browser.gatherUsageStats false
if errorlevel 1 pause
