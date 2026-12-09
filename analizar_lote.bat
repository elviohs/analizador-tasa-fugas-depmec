@echo off
setlocal
REM ==================================================================
REM  Analizador de fugas DEPMEC v3 - modo por lotes (sin ventana)
REM  Arrastre una carpeta con registros del CryoMonitor sobre este
REM  fichero, o ejecute:  analizar_lote.bat "C:\ruta\carpeta" [opciones]
REM  Opciones: --volumen 140 --qadm 1e-6 --pobj 1e-3 --idioma en ...
REM  (o un fichero analizador_lote.ini en la carpeta; ver el ejemplo)
REM  Resultados en <carpeta>\Informes_lote
REM ==================================================================
if "%~1"=="" goto uso
set "CARPETA=%~1"
shift
set "RESTO="
:bucle
if "%~1"=="" goto seguir
set "RESTO=%RESTO% %1"
shift
goto bucle
:seguir
cd /d "%~dp0"
title Analizador de fugas DEPMEC v3 - lote

set "PY="
py -3 -c "import sys" >nul 2>&1 && set "PY=py -3"
if not defined PY (python -c "import sys" >nul 2>&1 && set "PY=python")
if not defined PY goto sinpython

%PY% comprobar_entorno.py >nul 2>&1
if errorlevel 1 (
  echo Faltan paquetes de Python: ejecute antes ejecutar_v3.bat para instalarlos.
  goto fin
)
%PY% analizador_fugas_v3.py --lote "%CARPETA%"%RESTO%
if errorlevel 1 (
  echo.
  echo *** El lote termino con avisos o errores: revise el registro en Informes_lote. ***
)
goto fin

:uso
echo Arrastre una carpeta con registros del CryoMonitor sobre este fichero.
echo O desde la consola:  analizar_lote.bat "C:\ruta\carpeta" --volumen 140 --qadm 1e-6
goto fin

:sinpython
echo No se encuentra Python en este equipo. Use DET_FUGAS_IAC_V3.exe --lote "carpeta"
echo o instale Python 3.11 o 3.12 desde https://www.python.org

:fin
echo.
pause
