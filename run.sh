#!/usr/bin/env bash
# Start the job scraper. Usage: ./run.sh [dev]
#   (no args)  build the frontend and serve everything from http://localhost:8000
#   dev        run the Vite dev server with hot reload against the same backend
#
# Override the backend port with PORT=8001 ./run.sh
set -euo pipefail

cd "$(dirname "$0")"
BACKEND="$PWD/backend"
FRONTEND="$PWD/frontend"
PORT="${PORT:-8000}"

# A port left occupied by an earlier run otherwise fails deep inside uvicorn
# with a bare "[Errno 48] address already in use".
if lsof -nP -iTCP:"$PORT" -sTCP:LISTEN >/dev/null 2>&1; then
  echo "Port $PORT is already in use:" >&2
  lsof -nP -iTCP:"$PORT" -sTCP:LISTEN | tail -n +2 >&2
  echo >&2
  echo "Stop it:           kill \$(lsof -t -iTCP:$PORT -sTCP:LISTEN)" >&2
  echo "Or pick another:   PORT=8001 ./run.sh" >&2
  exit 1
fi

if [ ! -x "$BACKEND/.venv/bin/python" ]; then
  echo "Creating Python environment..."
  python3 -m venv "$BACKEND/.venv"
  "$BACKEND/.venv/bin/pip" install -q --upgrade pip
  "$BACKEND/.venv/bin/pip" install -q -r "$BACKEND/requirements.txt"
fi

if [ ! -d "$FRONTEND/node_modules" ]; then
  echo "Installing frontend dependencies..."
  (cd "$FRONTEND" && npm install)
fi

if [ "${1:-}" = "dev" ]; then
  echo "Backend  -> http://localhost:$PORT"
  echo "Frontend -> http://localhost:5173 (hot reload)"
  (cd "$BACKEND" && "$BACKEND/.venv/bin/uvicorn" app.main:app --reload --port "$PORT") &
  BACKEND_PID=$!
  trap 'kill $BACKEND_PID 2>/dev/null || true' EXIT
  cd "$FRONTEND" && VITE_API_PORT="$PORT" npm run dev
else
  echo "Building frontend..."
  (cd "$FRONTEND" && npm run build)
  echo
  echo "  Job Scraper -> http://localhost:$PORT"
  echo
  cd "$BACKEND" && exec "$BACKEND/.venv/bin/uvicorn" app.main:app --port "$PORT"
fi
