@echo off
cd /d "%~dp0"
echo ============================================
echo   LinkTouch - One-Click Environment Setup
echo ============================================
echo.
where py >nul 2>nul
if %errorlevel%==0 (
    set PY_CMD=py
) else (
    where python >nul 2>nul
    if %errorlevel%==0 (
        set PY_CMD=python
    ) else (
        echo [ERROR] Python 3.10+ not found. Please install Python from https://www.python.org/downloads/
        pause
        exit /b 1
    )
)
echo Using Python: %PY_CMD%
%PY_CMD% -m pip install --upgrade pip
%PY_CMD% -m pip install -r "%~dp0requirements.txt"
%PY_CMD% -m pip install uiautomator2
echo.
echo [OK] Setup complete! You can now run LinkTouch or connect your AI Agent.
pause
