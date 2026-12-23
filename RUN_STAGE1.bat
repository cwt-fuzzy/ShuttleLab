@echo off
cd /d "%~dp0"
python train_v2.py
if errorlevel 1 (
  echo Training failed. Please send the error screenshot.
  pause
  exit /b 1
)
echo Stage 1 complete. Open results_v2.
pause
