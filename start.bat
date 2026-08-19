@echo off
title CoreGuard

cd /d "%~dp0"

echo ==============================================
echo                CoreGuard
echo ==============================================
echo.

if not exist stress_guard.py (
    echo ERRO: stress_guard.py not found.
    echo.
    pause
    exit /b 1
)

if not exist config.json (
    echo ERRO: config.json not found.
    echo.
    pause
    exit /b 1
)

if exist STOP.flag (
    del /q STOP.flag
)

where py >nul 2>&1

if %errorlevel%==0 (
    py -3 stress_guard.py
    goto END
)

where python >nul 2>&1

if %errorlevel%==0 (
    python stress_guard.py
    goto END
)

echo ERRO: Python not found.
echo Execute install.bat first.
echo.

:END
echo.
pause