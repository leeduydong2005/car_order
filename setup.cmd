@echo off
setlocal
cd /d "%~dp0"
chcp 65001 >nul
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%~dp0scripts\setup.ps1" %*
if errorlevel 1 (
  echo Setup failed. See the error above.
  pause
  exit /b 1
)
echo Ready. Double-click start.cmd to launch the application.
pause
