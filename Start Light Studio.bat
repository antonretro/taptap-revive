@echo off
cd /d "%~dp0"
if exist "Light Studio.exe" (
  start "" "Light Studio.exe"
  exit /b
)
python -c "import aiohttp, numpy" 2>nul || python -m pip install --user -r requirements.txt
python launcher.py
