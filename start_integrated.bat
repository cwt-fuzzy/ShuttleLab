@echo off
cd /d "%~dp0"
setlocal
where py >nul 2>&1
if errorlevel 1 (
  set "PYTHON=python"
) else (
  set "PYTHON=py -3"
)
%PYTHON% -c "import sys; assert sys.version_info >= (3,9); import numpy, flask" >nul 2>&1
if errorlevel 1 (
  echo Installing dependencies for tactical laboratory...
  %PYTHON% -m pip install -r requirements_live.txt
  if errorlevel 1 goto fail
)
%PYTHON% lab_server.py
if errorlevel 1 goto fail
exit /b 0
:fail
echo.
echo Startup failed. Check Python installation, internet connection and port 8765.
pause
exit /b 1
