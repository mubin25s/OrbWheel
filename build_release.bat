@echo off
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
    python -m venv .venv
    ".venv\Scripts\pip.exe" install -r requirements.txt
)
".venv\Scripts\pip.exe" install pyinstaller
".venv\Scripts\pyinstaller.exe" --noconfirm --clean --windowed --onedir --name OrbWheel --icon assets\orbwheel.ico main.py

copy /Y install.bat "dist\OrbWheel\install.bat" >nul
copy /Y uninstall.bat "dist\OrbWheel\uninstall.bat" >nul
copy /Y README.md "dist\OrbWheel\README.md" >nul

powershell -NoProfile -Command "Compress-Archive -Path 'dist\OrbWheel\*' -DestinationPath 'dist\OrbWheel-Windows.zip' -Force"
echo.
echo Built dist\OrbWheel-Windows.zip! Upload this file to GitHub Releases.
pause
