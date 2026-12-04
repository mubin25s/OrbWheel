@echo off
cd /d "%~dp0"
if exist ".venv\Scripts\python.exe" (
    ".venv\Scripts\python.exe" context_menu.py --uninstall
) else (
    python context_menu.py --uninstall
)
echo.
echo OrbWheel has been removed from your right-click context menu.
pause
