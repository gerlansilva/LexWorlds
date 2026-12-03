#!/bin/bash
# Empacota o Python (programa + motor + dicionário) num executável só, para o Tauri levar junto.
set -euo pipefail
cd "$(dirname "$0")"
APP="$PWD"; RAIZ="$(dirname "$APP")"
test -f dicionarios/lexico_pt.tsv.gz || { echo "Falta app/dicionarios/lexico_pt.tsv.gz"; exit 1; }
ALVO="$(rustc -vV | sed -n 's/^host: //p')"
python3 -m PyInstaller --noconfirm --clean --onefile --name lexworlds-motor \
  --paths "$RAIZ/motor" --paths "$RAIZ/programa" --hidden-import trabalho \
  --add-data "$RAIZ/programa/interface:interface" --add-data "$RAIZ/programa/exemplo.txt:." \
  --add-data "$APP/dicionarios:dicionarios" \
  --add-data "$RAIZ/LICENSE:." --add-data "$RAIZ/CREDITOS.md:." \
  --distpath "$APP/dist" --workpath "$APP/build" --specpath "$APP/build" \
  "$RAIZ/programa/servidor.py"
mkdir -p src-tauri/binarios
cp dist/lexworlds-motor "src-tauri/binarios/lexworlds-motor-$ALVO"
echo "Motor pronto para $ALVO"
