@echo off
call "%~dp0Start.cmd" --setup
if errorlevel 1 exit /b 1
echo Ready. Open Start.cmd.
pause
