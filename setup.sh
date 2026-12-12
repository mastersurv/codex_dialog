#!/bin/sh
set -eu
cd "$(dirname "$0")"
python3 -m venv runtime/linux
runtime/linux/bin/python -m pip install -r requirements.txt
echo 'Готово. Запустите ./start.sh'
