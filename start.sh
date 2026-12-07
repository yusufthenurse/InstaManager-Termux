#!/data/data/com.termux/files/usr/bin/bash
set -e
cd "$(dirname "$0")"
. .venv/bin/activate
exec python app.py
