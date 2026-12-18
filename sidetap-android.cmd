@echo off
cd /d "%~dp0"
echo Starting 灵触 LinkTouch Android Viewer (http://127.0.0.1:8771)...
py "%~dp0android\android_viewer.py"
if errorlevel 1 (
    echo.
    echo 灵触 LinkTouch Android Viewer exited with an error.
    pause
)
