@echo off
cd /d "%~dp0"
if exist "OrbWheel.exe" (
    "OrbWheel.exe" --install
    goto :done
)
if not exist ".venv\Scripts\python.exe" (
    echo Creating virtual environment...
    python -m venv .venv
    ".venv\Scripts\pip.exe" install -r requirements.txt
)
".venv\Scripts\python.exe" context_menu.py --install

:done
echo.
echo OrbWheel is now registered in your right-click context menu!
echo (On Windows 11, click "Show more options" or Shift+Right-Click to see it.)
pause
