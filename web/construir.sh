#!/bin/bash
# Monta a versão web (pasta DESTINO) a partir do programa. Uso: web/construir.sh DESTINO   (rode na raiz do repositório)
set -e
D=$1; W=$(cd "$(dirname "$0")" && pwd); O=$(cd "$W/.." && pwd)
rm -rf "$D"; mkdir -p "$D/py/motor" "$D/py/programa" "$D/py/app/dicionarios" "$D/pyodide"
cp "$O"/programa/interface/{programa.css,programa.js,logo.svg} "$D/"
cp "$W"/{index.html,ponte.js,trabalhador.js} "$D/"
cp "$O"/motor/*.py "$D/py/motor/"
cp "$O"/programa/{servidor.py,trabalho.py,exemplo.txt} "$D/py/programa/"
cp "$W/ponte.py" "$D/py/programa/"
cp "$O"/app/dicionarios/* "$D/py/app/dicionarios/"
cp "$W"/pyodide/* "$D/pyodide/"
python3 - "$D" <<'P'
import json, os, sys
d = sys.argv[1]; lista = []
for raiz, _, fs in os.walk(d + "/py"):
    for f in fs:
        p = os.path.join(raiz, f); lista.append([p[len(d) + 1:], "/app/" + p[len(d) + 4:]])
json.dump(lista, open(d + "/arquivos.json", "w"))
P
touch "$D/.nojekyll"
