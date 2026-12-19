#!/bin/bash
# Instala el Banco EEZYbot (Mac y Linux). En Mac: doble clic. En Linux: bash instalar.command
cd "$(dirname "$0")" || exit 1
echo "== Banco EEZYbot: instalación =="

PY=""
for candidato in python3 python; do
  if command -v "$candidato" >/dev/null 2>&1 && "$candidato" -c 'import sys; sys.exit(0 if sys.version_info >= (3, 9) else 1)' 2>/dev/null; then
    PY="$candidato"; break
  fi
done
if [ -z "$PY" ]; then
  echo "No encontré Python 3.9 o más nuevo."
  echo "Instálalo desde https://www.python.org/downloads/ (o con: brew install python) y vuelve a abrir este archivo."
  read -r -p "Enter para cerrar"; exit 1
fi
echo "Usando $($PY --version)"

if [ ! -x .venv/bin/python ]; then
  echo "Creando el entorno virtual (.venv)…"
  "$PY" -m venv .venv || { echo "No se pudo crear el entorno virtual."; read -r -p "Enter para cerrar"; exit 1; }
fi
echo "Instalando dependencias…"
.venv/bin/python -m pip install --quiet --upgrade pip
.venv/bin/python -m pip install --quiet -r requirements.txt || { echo "Falló la instalación de dependencias (¿hay internet?)."; read -r -p "Enter para cerrar"; exit 1; }
echo "Instalando lo del laboratorio de dinámica (numpy, matplotlib)…"
.venv/bin/python -m pip install --quiet -r dinamica/requirements.txt || echo "Aviso: no se pudo instalar lo de dinamica/. El banco funciona igual; el laboratorio de dinámica no."

echo "Comprobando con el simulador…"
if .venv/bin/python -m eezybot --sim ping; then
  echo
  echo "Listo. Abre iniciar.command (con el robot) o iniciar-simulador.command (sin robot)."
else
  echo "La comprobación falló: revisa los mensajes de arriba."
fi
read -r -p "Enter para cerrar"
