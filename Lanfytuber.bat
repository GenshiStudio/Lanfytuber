@echo off
setlocal
cd /d "%~dp0"

set "PYTHON=%~dp0.venv\Scripts\python.exe"
set "PYTHONW=%~dp0.venv\Scripts\pythonw.exe"

if not exist "%PYTHON%" goto :setup

"%PYTHON%" -c "import PySide6, pyaudiowpatch" >nul 2>&1
if errorlevel 1 goto :setup

goto :run

:setup
echo.
echo [Lanfytuber] Preparando entorno de Windows...
echo.

where py >nul 2>&1
if errorlevel 1 (
    echo [Lanfytuber] No se encontro Python.
    echo Instala Python 3.10 o superior y vuelve a ejecutar este archivo.
    echo.
    pause
    exit /b 1
)

if not exist "%PYTHON%" (
    echo [Lanfytuber] Creando .venv...
    py -m venv .venv
    if errorlevel 1 goto :fail
)

echo [Lanfytuber] Instalando dependencias...
"%PYTHON%" -m pip install -r requirements.txt
if errorlevel 1 goto :fail

"%PYTHON%" -c "import PySide6, pyaudiowpatch" >nul 2>&1
if errorlevel 1 goto :fail

echo.
echo [Lanfytuber] Entorno listo.
echo.

:run
if exist "%PYTHONW%" (
    start "" "%PYTHONW%" -m lanfytuber
) else (
    "%PYTHON%" -m lanfytuber
)

endlocal
exit /b 0

:fail
echo.
echo [Lanfytuber] No se pudo preparar el entorno.
echo Revisa el error mostrado arriba.
echo.
pause
endlocal
exit /b 1
