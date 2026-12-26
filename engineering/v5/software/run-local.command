#!/bin/sh
# Start on loopback. No network installs, hardware commands or browser launches.
set -eu
cd "$(dirname "$0")"
if [ ! -x .venv/bin/python ]; then
  printf '%s\n' '처음 실행하기 전에 이 폴더에서 다음 명령으로 의존성을 설치하세요.' 'python3 -m venv .venv' '.venv/bin/python -m pip install -r requirements.txt'
  exit 1
fi
.venv/bin/python server.py pair
exec .venv/bin/python server.py serve
