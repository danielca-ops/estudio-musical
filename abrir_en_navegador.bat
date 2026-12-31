@echo off
title Estudio Musical
cd /d "%~dp0"
if not exist entorno\Scripts\python.exe goto falta
entorno\Scripts\python.exe app.py --navegador
if errorlevel 1 pause
exit /b 0
:falta
echo  Open instalar.bat first. / Primero abre instalar.bat.
pause
