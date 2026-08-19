@echo off
 title CoreGuard - Instalador

cd /d "%~dp0"

echo ==============================================
echo              COREGUARD - INSTALADOR
echo ==============================================
echo.

echo Searching Python...
echo.

where py >nul 2>&1

if %errorlevel%==0 (
    set "PYTHON=py -3"
    goto PYTHON_FOUND
)

where python >nul 2>&1

if %errorlevel%==0 (
    set "PYTHON=python"
    goto PYTHON_FOUND
)

echo Python not found
echo.
echo Download Python:
echo https://www.python.org/
echo.
echo During instalation check:
echo.
echo [x] Add Python to PATH
echo.
pause
exit /b 1


:PYTHON_FOUND

echo Python encontrado:
%PYTHON% --version

echo.
echo Instalando psutil...
echo.

%PYTHON% -m pip install --upgrade psutil

if %errorlevel% neq 0 (
    echo.
    echo ==============================================
    echo ERRO: nao foi possivel instalar psutil.
    echo ==============================================
    echo.
    pause
    exit /b 1
)

if not exist logs (
    mkdir logs
)

if not exist config.json (
    echo Criando config.json...

    (
        echo {
        echo     "cpu_limit_percent": 50,
        echo     "required_stress_seconds": 30,
        echo     "sample_interval_seconds": 1,
        echo     "grace_below_limit_seconds": 3,
        echo     "shutdown_countdown_seconds": 15
        echo }
    ) > config.json
)

echo.
echo ==============================================
echo INSTALACAO CONCLUIDA
echo ==============================================
echo.
echo Para iniciar:
echo     start.bat
echo.
echo Para parar:
echo     stop.bat
echo.

pause