@echo off
cd /d "%~dp0"
if not exist entorno\Scripts\pythonw.exe goto falta
start "" entorno\Scripts\pythonw.exe app.py
exit /b 0
:falta
echo  Open instalar.bat first. / Primero abre instalar.bat.
pause
