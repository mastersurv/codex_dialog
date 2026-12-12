#!/bin/sh
set -eu
cd "$(dirname "$0")"
if [ ! -x runtime/linux/bin/python ]; then
    echo 'Сначала запустите ./setup.sh' >&2
    exit 1
fi
exec runtime/linux/bin/python assistant.py
