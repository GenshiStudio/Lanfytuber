@echo off
setlocal
cd /d "%~dp0"

set "PYTHONW=%~dp0.venv\Scripts\pythonw.exe"
set "PYTHON=%~dp0.venv\Scripts\python.exe"

if not exist "%PYTHON%" (
    echo.
    echo [Lanfytuber] No se encontro el entorno virtual .venv
    echo.
    echo Crea el entorno e instala las dependencias con:
    echo.
    echo   py -m venv .venv
    echo   .venv\Scripts\python.exe -m pip install -r requirements.txt
    echo.
    pause
    exit /b 1
)

if exist "%PYTHONW%" (
    start "" "%PYTHONW%" -m lanfytuber
) else (
    start "" "%PYTHON%" -m lanfytuber
)

endlocal
exit /b 0
