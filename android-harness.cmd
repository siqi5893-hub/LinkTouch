@echo off
chcp 65001 >nul
py "%~dp0android\android_helpers.py" %*
