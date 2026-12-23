@echo off
cd /d "%~dp0"
powershell.exe -NoProfile -ExecutionPolicy RemoteSigned -Command ". .\scripts\env.ps1; Set-Location frontend; node .\guided.mjs"
pause
