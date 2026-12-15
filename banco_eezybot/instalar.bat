@echo off
rem Instala el Banco EEZYbot en Windows. Doble clic.
cd /d "%~dp0"
echo == Banco EEZYbot: instalacion ==

if not exist "requirements.txt" (
  echo No encuentro requirements.txt. Descomprime primero el zip y abre instalar.bat desde la carpeta descomprimida.
  pause
  exit /b 1
)

set "PY="
where py >nul 2>nul && py -3 -c "import sys; sys.exit(0 if sys.version_info >= (3, 9) else 1)" >nul 2>nul && set "PY=py -3"
if not defined PY (
  where python >nul 2>nul && python -c "import sys; sys.exit(0 if sys.version_info >= (3, 9) else 1)" >nul 2>nul && set "PY=python"
)
if not defined PY (
  echo No encontre Python 3.9 o mas nuevo.
  echo Instalalo desde https://www.python.org/downloads/ marcando "Add python.exe to PATH" y vuelve a abrir este archivo.
  pause
  exit /b 1
)

if not exist ".venv\Scripts\python.exe" (
  echo Creando el entorno virtual...
  %PY% -m venv .venv || (echo No se pudo crear el entorno virtual. & pause & exit /b 1)
)
echo Instalando dependencias...
".venv\Scripts\python.exe" -m pip install --quiet --upgrade pip
".venv\Scripts\python.exe" -m pip install --quiet -r requirements.txt || (echo Fallo la instalacion de dependencias. Hay internet? & pause & exit /b 1)
echo Instalando lo del laboratorio de dinamica (numpy, matplotlib)...
".venv\Scripts\python.exe" -m pip install --quiet -r dinamica\requirements.txt || echo Aviso: no se pudo instalar lo de dinamica. El banco funciona igual; el laboratorio de dinamica no.

echo Comprobando con el simulador...
".venv\Scripts\python.exe" -m eezybot --sim ping && (
  echo.
  echo Listo. Abre iniciar.bat ^(con el robot^) o iniciar-simulador.bat ^(sin robot^).
) || echo La comprobacion fallo: revisa los mensajes de arriba.
pause
