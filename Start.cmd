@echo off
setlocal
cd /d "%~dp0"
if not exist "runtime\env\Scripts\pythonw.exe" (
  echo Run Setup.cmd first.
  pause
  exit /b 1
)
start "" "runtime\env\Scripts\pythonw.exe" "assistant.py"
