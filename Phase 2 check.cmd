@echo off
cd /d "%~dp0"
echo This check opens and reopens the real webcam in preview mode.
echo It leaves AI and automatic incident recording off. Close any other camera app.
choice /C YN /M "Start webcam verification"
if errorlevel 2 exit /b 1
powershell.exe -NoProfile -ExecutionPolicy RemoteSigned -File ".\scripts\check-vision.ps1" -Phase 2
set "result=%errorlevel%"
pause
exit /b %result%
