#!/bin/bash
# Abre la interfaz con el simulador: sirve para practicar sin el robot.
cd "$(dirname "$0")" || exit 1
[ -x .venv/bin/python ] || bash ./instalar.command
echo "Abriendo el banco (simulador) en el navegador. Para cerrarlo: Ctrl+C en esta ventana."
.venv/bin/python -m eezybot --sim web "$@"
