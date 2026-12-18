@echo off
echo Stopping 灵触 LinkTouch Android web viewer (port 8771)...
for /f "tokens=5" %%a in ('netstat -ano -p tcp ^| findstr /R ":8771 .*LISTENING"') do (
    taskkill /F /PID %%a >nul 2>&1
)
echo 灵触 LinkTouch Android stopped cleanly.
timeout /t 2
