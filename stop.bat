@echo off
title CoreGuard - Stop

cd /d "%~dp0"

echo ==============================================
echo       STOPPING COREGUARD
echo ==============================================
echo.

echo STOP > STOP.flag

echo Stop sign sent.
echo.

timeout /t 2 /nobreak >nul

echo Monitoring concluded or being concluded.
echo.

pause