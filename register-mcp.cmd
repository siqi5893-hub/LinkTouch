@echo off
cd /d "%~dp0"
where py >nul 2>nul
if %errorlevel%==0 (
    py "%~dp0scripts\register_mcp.py"
) else (
    python "%~dp0scripts\register_mcp.py"
)
if "%1"=="--no-pause" exit /b 0
pause
