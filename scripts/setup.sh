#!/bin/sh
set -eu
cd "$(dirname "$0")/.."

if [ ! -x .venv/bin/python ]; then
  "${PYTHON:-python3}" -m venv .venv
fi

.venv/bin/python -m pip install -r backend/requirements.txt
cp backend/requirements.txt .venv/relay-installed.txt

if command -v npm >/dev/null 2>&1; then
  (cd frontend && npm install && npm run build)
else
  echo "Warning: npm not found; skipping frontend build." >&2
fi

.venv/bin/python scripts/seed.py
