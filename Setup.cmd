@echo off
setlocal
cd /d "%~dp0"
set "PY=%USERPROFILE%\.cache\codex-runtimes\codex-primary-runtime\dependencies\python\python.exe"
if exist "%PY%" (
  "%PY%" -m venv runtime\env
) else (
  py -3.12 -m venv runtime\env
)
if errorlevel 1 goto fail
"runtime\env\Scripts\python.exe" -m pip install -r requirements.txt
if errorlevel 1 goto fail
"runtime\env\Scripts\python.exe" setup_model.py
if errorlevel 1 goto fail
echo Ready. Open Start.cmd.
pause
exit /b 0
:fail
echo Setup failed. Check the message above.
pause
exit /b 1
