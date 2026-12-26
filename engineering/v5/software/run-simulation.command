#!/bin/sh
# Share the dashboard and simulated motor service in one foreground session.
set -eu
cd "$(dirname "$0")"
py=.venv/bin/python
if [ ! -x "$py" ]; then
  printf '%s\n' '먼저 python3 -m venv .venv 및 .venv/bin/python -m pip install -r requirements.txt 를 실행하세요.'
  exit 1
fi
"$py" -B motor.py check
"$py" -B motor.py serve &
motor=$!
web=
cleanup() {
  if [ -n "$web" ]; then kill "$web" 2>/dev/null || true; wait "$web" 2>/dev/null || true; fi
  kill "$motor" 2>/dev/null || true
  wait "$motor" 2>/dev/null || true
}
trap cleanup EXIT
trap 'exit 130' INT TERM HUP
"$py" -B - <<'PY'
import time
from drive.ipc import call
from store import init
db=init()
for _ in range(50):
    if call(db)['mode']=='simulation':
        break
    time.sleep(.1)
else:
    raise SystemExit('시뮬레이션 전용 서비스가 필요합니다. 기존 서비스를 확인하세요.')
PY
kill -0 "$motor"
"$py" -B server.py pair
"$py" -B server.py serve &
web=$!
wait "$web"
