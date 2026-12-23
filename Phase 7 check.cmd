@echo off
cd /d "%~dp0"
powershell.exe -NoProfile -ExecutionPolicy RemoteSigned -File ".\scripts\check-vision.ps1" -Phase 7
set "result=%errorlevel%"
if /i not "%~1"=="--no-pause" pause
exit /b %result%
