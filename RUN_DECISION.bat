@echo off
cd /d "%~dp0"
python run_decision.py
if errorlevel 1 (
  echo Experiment failed. Please send the error screenshot.
  pause
  exit /b 1
)
echo Decision engine complete. Open results_v2_decision.
pause
