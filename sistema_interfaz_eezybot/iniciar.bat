@echo off
rem Abre la interfaz del Banco EEZYbot en el navegador (con el robot conectado por USB).
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" call instalar.bat
echo Abriendo el banco en el navegador. Para cerrarlo: Ctrl+C en esta ventana.
".venv\Scripts\python.exe" -m eezybot web %*
pause
