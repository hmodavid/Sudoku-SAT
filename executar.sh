#!/usr/bin/env sh
# Inicializador do SudokuSAT (Linux e macOS).
# Uso: ./executar.sh              abre o app
#      ./executar.sh --sem-mouse  abre o app sem captura do mouse
#      ./executar.sh passo        passo a passo em texto (Enter avanca)
#      ./executar.sh texto        resolve e imprime
cd "$(dirname "$0")" || exit 1
PY=$(command -v python3 || command -v python)
if [ -z "$PY" ] || ! "$PY" -c "import sys; sys.exit(sys.version_info < (3, 9))"; then
  echo "Python 3.9 ou mais novo nao encontrado. Instale em https://www.python.org/downloads/"
  exit 1
fi
if [ ! -x .venv/bin/python ]; then
  echo "Preparando o ambiente (so na primeira vez)..."
  "$PY" -m venv .venv || { rm -rf .venv; echo "Falha ao criar o ambiente virtual (Debian/Ubuntu: sudo apt install python3-venv)."; exit 1; }
  .venv/bin/python -m pip install -q -r requirements.txt || { rm -rf .venv; echo "Falha ao instalar o python-sat. Verifique a internet."; exit 1; }
fi
case "$1" in
  passo) shift; exec .venv/bin/python sudoku_sat.py --passo "$@" ;;
  texto) shift; exec .venv/bin/python sudoku_sat.py "$@" ;;
  *) exec .venv/bin/python app.py "$@" ;;
esac
