@echo off
rem BlinkUI Companion: needs Python 3 (Microsoft Store "Python 3.12" or python.org).
cd /d "%~dp0"
where py >nul 2>nul && (py -3 blinkui_companion.py & goto :end)
where python >nul 2>nul && (python blinkui_companion.py & goto :end)
echo Python 3 is not installed. Get it from the Microsoft Store (search "Python") or python.org, then try again.
start "" "https://www.python.org/downloads/"
:end
pause
