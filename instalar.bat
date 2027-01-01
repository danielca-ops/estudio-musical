@echo off
setlocal
title Estudio Musical - Install / Instalar
cd /d "%~dp0"
if not exist app.py goto sinextraer

echo.
echo  Installing Estudio Musical in this folder.
echo  The first time it needs about 10 GB and takes a while.
echo.
echo  Instalando Estudio Musical en esta carpeta.
echo  La primera vez ocupa unos 10 GB y tarda bastante.
echo.

py -3.11 --version >nul 2>&1
if not errorlevel 1 goto entorno
echo  Python 3.11 is missing. Installing it with winget...
echo  Falta Python 3.11. Lo instalo con winget...
winget install -e --id Python.Python.3.11 --scope user --accept-package-agreements --accept-source-agreements
if errorlevel 1 goto sinpython
echo.
echo  Python installed. Close this window and open instalar.bat again.
echo  Python instalado. Cierra esta ventana y abre instalar.bat otra vez.
pause
exit /b 0

:entorno
if not exist entorno\Scripts\python.exe py -3.11 -m venv entorno
if errorlevel 1 goto fallo
set "PY=entorno\Scripts\python.exe"
"%PY%" -m pip install --upgrade pip
if errorlevel 1 goto fallo

set "TORCH=https://download.pytorch.org/whl/cu124"
nvidia-smi >nul 2>&1
if errorlevel 1 set "TORCH=https://download.pytorch.org/whl/cpu"
echo.
echo  Step 1 of 3: AI engine, the big download / Paso 1 de 3: motor de IA, la descarga grande
"%PY%" -m pip install torch==2.5.1 --index-url %TORCH%
if errorlevel 1 goto fallo
echo.
echo  Step 2 of 3: audio libraries / Paso 2 de 3: librerias de audio
"%PY%" -m pip install -r requirements.txt
if errorlevel 1 goto fallo
rem YouTube cambia a menudo: yt-dlp se actualiza siempre, y si falla se sigue con el que hay
"%PY%" -m pip install --upgrade "yt-dlp[default,deno]"
echo.
echo  Step 3 of 3: AI models, 2 GB / Paso 3 de 3: modelos de IA, 2 GB
"%PY%" comprobar.py
if errorlevel 1 goto fallo
echo.
powershell -NoProfile -ExecutionPolicy Bypass -File acceso_directo.ps1
echo.
echo  Done. Open "Estudio Musical" from your desktop.
echo  Listo. Abre "Estudio Musical" desde el escritorio.
pause
exit /b 0

:sinextraer
echo  Extract the whole ZIP into a folder first and open instalar.bat from there.
echo  Primero extrae el ZIP completo en una carpeta y abre instalar.bat desde ahi.
pause
exit /b 1
:sinpython
echo  Python could not be installed. Get Python 3.11 from python.org and try again.
echo  No he podido instalar Python. Descarga Python 3.11 de python.org y repite.
pause
exit /b 1
:fallo
echo.
echo  The installation failed. You can open instalar.bat again: it continues where it stopped.
echo  If it fails again, copy the last lines and report them at
echo  La instalacion ha fallado. Puedes abrir instalar.bat otra vez: sigue por donde iba.
echo  Si vuelve a fallar, copia las ultimas lineas y avisa en
echo  https://github.com/danielca-ops/estudio-musical/issues
pause
exit /b 1
