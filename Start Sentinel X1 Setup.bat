@echo off
rem Double-click this to run Sentinel X1 Setup on Windows. Safe to run more than once.
setlocal

rem The tool changes the hotspot, hosts file and firewall, so it needs administrator rights.
net session >nul 2>&1
if errorlevel 1 (
    echo Asking for administrator rights...
    powershell -NoProfile -ExecutionPolicy Bypass -Command "Start-Process -FilePath '%~f0' -Verb RunAs"
    exit /b
)

cd /d "%~dp0setup"
if errorlevel 1 (
    echo Could not find the setup folder next to this file.
    pause
    exit /b 1
)

where py >nul 2>&1
if errorlevel 1 (
    echo Python 3 is not installed. Get it from https://www.python.org/downloads/windows/
    echo On the first installer screen, tick "Add python.exe to PATH".
    pause
    exit /b 1
)

echo Installing what the tool needs (first run only; takes a minute)...
py -3 -m pip install -r requirements.txt
if errorlevel 1 (
    echo Installing failed. See the messages above.
    pause
    exit /b 1
)

echo Starting Sentinel X1 Setup. Keep this window open until you are done.
py -3 sentinel_x1_setup.py
pause
