@echo off
setlocal
cd /d "%~dp0"

where python >nul 2>nul
if %errorlevel%==0 (
  python server.py
  exit /b %errorlevel%
)

set "BUNDLED_PY=%USERPROFILE%\.cache\codex-runtimes\codex-primary-runtime\dependencies\python\python.exe"
if exist "%BUNDLED_PY%" (
  "%BUNDLED_PY%" server.py
  exit /b %errorlevel%
)

echo Python was not found. Install Python 3 or run with the bundled Codex Python path.
pause
