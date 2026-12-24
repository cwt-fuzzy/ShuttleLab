@echo off
cd /d "%~dp0"
setlocal
set "OPENBLAS_NUM_THREADS=1"
set "OMP_NUM_THREADS=1"
set "MKL_NUM_THREADS=1"
python -m pip install -r requirements_online.txt
if errorlevel 1 goto fail
python build_online.py
if errorlevel 1 goto fail
set "ONLINE_OPEN_BROWSER=1"
python online_server.py
goto end
:fail
echo Installation or build failed. Check the messages above.
:end
pause
