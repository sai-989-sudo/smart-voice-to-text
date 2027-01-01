#!/usr/bin/env bash
# Sets everything up on the first run, then starts all three parts.
# Open http://localhost:3000 when it is ready. Press Ctrl+C to stop.
set -euo pipefail
cd "$(dirname "$0")"

fail() { echo "$1" >&2; exit 1; }

# Node.js 20.19 or newer, which the web page's build tool needs
command -v node >/dev/null && command -v npm >/dev/null || fail "Please install Node.js 22 from https://nodejs.org"
node -e 'const [a,b]=process.versions.node.split(".").map(Number); process.exit(a>22||(a===22&&b>=12)||(a===20&&b>=19)?0:1)' \
  || fail "Node.js $(node -v) is too old. Please install version 22 from https://nodejs.org"

if [ ! -x .venv/bin/python ]; then
  for candidate in python3.12 python3.13 python3.11 python3.10 python3; do
    if command -v "$candidate" >/dev/null &&
       "$candidate" -c 'import sys; sys.exit(not (3, 10) <= sys.version_info[:2] <= (3, 14))' 2>/dev/null; then
      python="$candidate"; break
    fi
  done
  [ -n "${python:-}" ] || fail "Please install Python 3.12 from https://www.python.org/downloads (3.10 to 3.14 work)"
  "$python" -m venv .venv
fi

for port in 3000 5001 8080; do
  if .venv/bin/python -c "import socket,sys; s=socket.socket(); s.settimeout(1); sys.exit(s.connect_ex(('127.0.0.1',$port)))"; then
    fail "Port $port is already in use. Close the other program (or an earlier copy of this app) and try again."
  fi
done

echo "Checking Python packages..."
.venv/bin/python -m pip install -q --disable-pip-version-check -r backend/requirements.txt
(cd backend && ../.venv/bin/python -c "import speech; speech.ensure_model()")
for part in database frontend; do
  [ -d "$part/node_modules" ] || (cd "$part" && npm install --no-audit --no-fund)
done

trap 'trap - EXIT; kill $(jobs -p) 2>/dev/null; wait 2>/dev/null' EXIT INT TERM
(cd backend && exec ../.venv/bin/python app.py) &
if [ -n "${MONGO_URL:-}" ]; then
  (cd database && exec node server.js) &
else
  (cd database && exec node demo.js) &
fi
(cd frontend && exec node node_modules/vite/bin/vite.js --strictPort) &
echo "Starting. Open http://localhost:3000"
wait
