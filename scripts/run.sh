#!/bin/sh
set -eu
cd "$(dirname "$0")/.."

if [ ! -x .venv/bin/python ]; then
  "${PYTHON:-python3}" -m venv .venv
fi

if ! cmp -s backend/requirements.txt .venv/relay-installed.txt 2>/dev/null; then
  .venv/bin/python -m pip install -r backend/requirements.txt
  cp backend/requirements.txt .venv/relay-installed.txt
fi

if [ ! -f frontend/dist/index.html ] && command -v npm >/dev/null 2>&1; then
  (cd frontend && ([ -d node_modules ] || npm install) && npm run build)
fi

exec .venv/bin/python -m uvicorn backend.app.main:create_app --factory --host 127.0.0.1 --port "${PORT:-8000}"
