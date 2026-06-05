@echo off
cd /d "%~dp0"
pythonw launch_gui.pyw
if errorlevel 1 (
  echo.
  echo The GUI could not start. Install dependencies first, then try again.
  echo.
  pause
)
