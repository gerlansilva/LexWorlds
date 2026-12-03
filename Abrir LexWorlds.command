#!/bin/bash
# Abre o programa no navegador. Para fechar, feche esta janela do Terminal.
cd "$(dirname "$0")" || exit 1
PASTA="$HOME/LexWorlds"
[ -d "$HOME/AnaliseTextual" ] && [ ! -d "$PASTA" ] && PASTA="$HOME/AnaliseTextual"
AMBIENTE="$PASTA/.ambiente"

parar() { echo; echo "$1"; read -r -p "Aperte Enter para fechar."; exit 1; }

command -v python3 >/dev/null || parar "Não achei o Python 3. Instale em https://www.python.org/downloads/ e abra de novo."

if [ ! -x "$AMBIENTE/bin/python" ] || ! "$AMBIENTE/bin/python" -c "import numpy, pypdf" 2>/dev/null; then
  echo "Primeira vez: preparando (precisa de internet, leva um ou dois minutos)..."
  python3 -m venv "$AMBIENTE" || parar "Não consegui preparar o Python."
  "$AMBIENTE/bin/python" -m pip install --quiet numpy pypdf || parar "Não consegui baixar o que faltava. Confira a internet."
fi

PYTHONDONTWRITEBYTECODE=1 "$AMBIENTE/bin/python" programa/servidor.py || parar "O programa parou com erro (veja acima)."
