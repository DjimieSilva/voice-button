#!/bin/sh
# Abre a app a partir do código, no Mac. Precisa de Python 3.11 ou mais recente, de python.org.
cd "$(dirname "$0")" || exit 1
if [ ! -f .venv/ready ]; then
  echo "Setting up. This happens only once and takes a few minutes."
  python3 -m venv .venv && .venv/bin/python -m pip install --disable-pip-version-check -r requirements.txt && touch .venv/ready || { echo "The setup did not finish."; exit 1; }
fi
nohup .venv/bin/python app/ditado.py >/dev/null 2>&1 &
