@echo off
cd /d "%~dp0"
echo Stopping 灵触 LinkTouch iOS web viewer (port 8770)...
for /f "tokens=5" %%a in ('netstat -ano -p tcp ^| findstr /R ":8770 .*LISTENING"') do (
    taskkill /F /PID %%a >nul 2>&1
)
echo Stopping iOS WDA (removing watermark) and tunnel...
call "%~dp0phone-harness.cmd" down
for /f "tokens=2" %%a in ('tasklist /FI "IMAGENAME eq ios.exe" /NH ^| findstr /I "ios.exe"') do (
    taskkill /F /PID %%a >nul 2>&1
)
echo 灵触 LinkTouch iOS stopped cleanly.
timeout /t 3
