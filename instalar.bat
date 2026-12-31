@echo off
setlocal
title Instalar Estudio Musical
cd /d "%~dp0"
if not exist app.py goto sinextraer

echo.
echo  Instalando Estudio Musical 2 en esta carpeta.
echo  La primera vez ocupa unos 8 GB y tarda bastante.
echo  Si ya tenias la version 1, solo descarga lo nuevo.
echo.

py -3.11 --version >nul 2>&1
if not errorlevel 1 goto entorno
echo  Falta Python 3.11. Lo instalo con winget...
winget install -e --id Python.Python.3.11 --scope user --accept-package-agreements --accept-source-agreements
if errorlevel 1 goto sinpython
echo.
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
echo  Paso 1 de 3: motor de IA (la descarga grande)
"%PY%" -m pip install torch==2.5.1 torchaudio==2.5.1 --index-url %TORCH%
if errorlevel 1 goto fallo
echo.
echo  Paso 2 de 3: librerias de audio
"%PY%" -m pip install -r requirements.txt
if errorlevel 1 goto fallo
echo.
echo  Paso 3 de 3: modelos de separacion
"%PY%" comprobar.py
if errorlevel 1 goto fallo
echo.
powershell -NoProfile -ExecutionPolicy Bypass -File acceso_directo.ps1
echo.
echo  Listo. Abre "Estudio Musical" desde el escritorio.
pause
exit /b 0

:sinextraer
echo  Primero extrae el ZIP completo en una carpeta y abre instalar.bat desde ahi.
pause
exit /b 1
:sinpython
echo  No he podido instalar Python. Descarga Python 3.11 de python.org y repite.
pause
exit /b 1
:fallo
echo.
echo  La instalacion ha fallado. Copia las ultimas lineas y mandaselas a Claude.
echo  Puedes volver a abrir instalar.bat: sigue por donde iba.
pause
exit /b 1
