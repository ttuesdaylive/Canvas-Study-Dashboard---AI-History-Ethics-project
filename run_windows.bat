@echo off
title Canvas Study Dashboard
echo ============================================
echo   Canvas Study Dashboard - first-time setup
echo ============================================
echo Installing dependencies (only takes a moment)...
python -m pip install -r requirements.txt
if errorlevel 1 (
  echo.
  echo Could not run "python". Make sure Python 3 is installed and added to PATH.
  echo Get it here: https://www.python.org/downloads/
  echo.
  pause
  exit /b 1
)
echo Starting...
python canvas_dashboard.py
pause
