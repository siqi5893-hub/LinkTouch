@echo off
set "PYTHONPATH=%~dp0src;%PYTHONPATH%"
py -m phone_harness %*
