#!/bin/bash
# Arma un zip del proyecto para pasárselo a otra persona.
#   ./empaquetar.sh                       -> compartir/BancoEEZYbot.zip
#   ./empaquetar.sh ~/Downloads/otro.zip  -> donde digas
# Deja fuera lo que se reinstala o se regenera (.venv, node_modules, cachés), los reportes, los zips viejos y el póster (poster/).
# Entra todo lo demás, también compartir/*.stl y traspaso/ (fotos, videos y notas para quien sigue).
cd "$(dirname "$0")" || exit 1
SALIDA="${1:-compartir/BancoEEZYbot.zip}"
case "$SALIDA" in /*) ;; *) SALIDA="$PWD/$SALIDA" ;; esac
mkdir -p "$(dirname "$SALIDA")"
rm -f "$SALIDA"
TMP=$(mktemp -d)
DEST="$TMP/BancoEEZYbot"
mkdir -p "$DEST"
rsync -a \
  --exclude '.venv/' --exclude 'node_modules/' --exclude 'reportes/' --exclude 'poster/' --exclude 'compartir/*.zip' \
  --exclude '__pycache__/' --exclude '.pytest_cache/' --exclude '.DS_Store' --exclude '*.tmp' \
  ./ "$DEST/"
(cd "$TMP" && zip -qr -X "$SALIDA" BancoEEZYbot)
rm -rf "$TMP"
echo "Listo: $SALIDA ($(du -h "$SALIDA" | cut -f1))"
