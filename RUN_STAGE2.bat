@echo off
cd /d "%~dp0"
python research_v2.py
if errorlevel 1 (
  echo Experiment failed. Please send the error screenshot.
  pause
  exit /b 1
)
echo Stage 2 complete. Open results_v2_stage2.
pause
