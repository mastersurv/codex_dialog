@echo off
setlocal
cd /d "%~dp0" || exit /b 1
set "BASE=%LOCALAPPDATA%\Dialog\win-v1"
set "ENV_DIR=%BASE%\env"
set "PYTHONHOME="
set "PYTHONPATH="
set "UV_PYTHON_INSTALL_DIR=%BASE%\python"
set "UV_HTTP_TIMEOUT=300"
set "UV=%BASE%\uv.exe"
if not exist "%BASE%" mkdir "%BASE%"
if exist "%ENV_DIR%\Scripts\python.exe" (
  "%ENV_DIR%\Scripts\python.exe" -c "import sys" >nul 2>&1
  if not errorlevel 1 goto launch
)
echo Preparing Python 3.12 for Dialog...
set "PY=%USERPROFILE%\.cache\codex-runtimes\codex-primary-runtime\dependencies\python\python.exe"
if exist "%PY%" (
  "%PY%" -c "import sys,tkinter; assert sys.version_info[:2]==(3,12) and sys.maxsize>2**32" >nul 2>&1
  if not errorlevel 1 goto local
)
if not exist "%UV%" (
  echo Downloading uv...
  curl.exe -fL --retry 2 --connect-timeout 15 --max-time 300 -o "%BASE%\uv.zip" "https://github.com/astral-sh/uv/releases/download/0.8.22/uv-x86_64-pc-windows-msvc.zip" || goto fail
  powershell.exe -NoProfile -Command "if ((Get-FileHash -LiteralPath (Join-Path $env:BASE 'uv.zip')).Hash -ne '5049375aa2a5162f132b2c1cb992e25d42d47d934cab8c174dbe6f60973dcc12') {exit 1}" || goto fail
  tar.exe -xf "%BASE%\uv.zip" -C "%BASE%" uv.exe || goto fail
)
"%UV%" --native-tls venv --managed-python --python 3.12 "%ENV_DIR%" || goto fail
goto launch
:local
"%PY%" -m venv "%ENV_DIR%" || goto fail
:launch
"%ENV_DIR%\Scripts\python.exe" bootstrap.py %1
if errorlevel 1 goto fail
exit /b 0
:fail
echo Could not start Dialog. Check your connection and the error above.
pause
exit /b 1
