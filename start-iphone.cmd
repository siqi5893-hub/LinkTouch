@echo off
rem Double-click entry point: starts the viewer + phone link (same as `py launch.py`).
cd /d "%~dp0"
py launch.py
if errorlevel 1 (
    echo.
    echo 灵触 LinkTouch exited with an error. Read the message above.
    pause
)
