@echo off
chcp 65001 >nul
cd /d "%~dp0"
where py >nul 2>nul
if %errorlevel%==0 (
  py -3 -m pip install -r requirements.txt
  if errorlevel 1 goto :fail
  py -3 experiment.py
) else (
  python -m pip install -r requirements.txt
  if errorlevel 1 goto :fail
  python experiment.py
)
if errorlevel 1 goto :fail
start "" "ShuttleLab.html"
pause
exit /b 0
:fail
echo 运行失败，请截图发送给我。确认已安装 Python 3.10 或更高版本且网络可用。
pause
exit /b 1
