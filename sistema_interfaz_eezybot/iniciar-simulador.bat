@echo off
rem Abre la interfaz con el simulador: sirve para practicar sin el robot.
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" call instalar.bat
echo Abriendo el banco (simulador) en el navegador. Para cerrarlo: Ctrl+C en esta ventana.
".venv\Scripts\python.exe" -m eezybot --sim web %*
pause
