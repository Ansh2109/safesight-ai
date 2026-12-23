@echo off
cd /d "%~dp0"
powershell.exe -NoProfile -ExecutionPolicy RemoteSigned -File ".\scripts\check-vision.ps1" -Phase 3
set "result=%errorlevel%"
pause
exit /b %result%
