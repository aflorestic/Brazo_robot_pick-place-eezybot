#!/bin/bash
# Abre la interfaz del Banco EEZYbot en el navegador (con el robot conectado por USB).
cd "$(dirname "$0")" || exit 1
[ -x .venv/bin/python ] || bash ./instalar.command
echo "Abriendo el banco en el navegador. Para cerrarlo: Ctrl+C en esta ventana."
.venv/bin/python -m eezybot web "$@"
