@echo off
cd /d "%~dp0"
echo Installing the app. Please wait...
where py >nul 2>nul && (py -m pip install -r requirements.txt) || (python -m pip install -r requirements.txt)
echo.
echo Done! Now double-click 2_start.bat
pause
