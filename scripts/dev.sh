#!/usr/bin/env bash
# Start the PKGE backend and frontend together for local development.
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"

if [ ! -d "frontend/node_modules" ]; then
  echo "→ Installing frontend dependencies…"
  (cd frontend && npm install --no-audit --no-fund)
fi

cleanup() {
  echo
  echo "→ Stopping PKGE…"
  kill 0 2>/dev/null || true
}
trap cleanup EXIT INT TERM

echo "→ Backend  http://localhost:8000  (docs at /api/docs)"
(
  cd backend
  exec python3 -m uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
) &

sleep 2

echo "→ Frontend http://localhost:5173"
(
  cd frontend
  exec npm run dev -- --host 0.0.0.0
) &

wait
