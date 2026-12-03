@echo off
setlocal
cd /d "%~dp0"
chcp 65001 >nul
set PYTHONUTF8=1
if not exist ".venv\Scripts\python.exe" (
  echo Please run setup.cmd first.
  pause
  exit /b 1
)
echo Opening the Streamlit analysis view on http://127.0.0.1:8502
".venv\Scripts\python.exe" -m streamlit run app.py --server.port 8502 --server.headless false
if errorlevel 1 pause
