@echo off
cd /d "%~dp0"
py -3.11 -m pip install -r requirements.txt
if errorlevel 1 (
  python -m pip install -r requirements.txt
)
echo.
echo Dependencies installed. You can now run "Launch STM32 Tool.bat".
pause
