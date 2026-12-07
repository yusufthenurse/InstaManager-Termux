#!/data/data/com.termux/files/usr/bin/bash
set -e
cd "$(dirname "$0")"
pkg update
pkg install -y python python-pillow
python -m venv --system-site-packages .venv
. .venv/bin/activate
python -m pip install setuptools wheel
python -m pip install --extra-index-url https://termux-user-repository.github.io/pypi/ -r requirements.txt
python -c 'import flask, instagrapi; print("Kurulum tamamlandı.")'
