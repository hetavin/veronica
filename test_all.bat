@echo off
rem The tests of Veronica with real keys and clicks. The result is also in build\test_all.txt
title Veronica tests
cd /d "%~dp0"
set PYTHONIOENCODING=utf-8
set PYTHONDONTWRITEBYTECODE=1
chcp 65001 >nul
venv\Scripts\python.exe check_all.py --hands
echo.
pause
