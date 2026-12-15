@echo off
setlocal
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%~dp0scripts\start.ps1" -Monitor
set "launchResult=%errorlevel%"
if not "%launchResult%"=="0" pause
exit /b %launchResult%
