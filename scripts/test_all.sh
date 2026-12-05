#!/usr/bin/env bash
# Run the full backend + frontend verification suite.
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"

echo "== Backend tests =="
(cd backend && python3 -m pytest -q)

echo
echo "== Frontend typecheck =="
(cd frontend && npm run typecheck)

echo
echo "== Frontend tests =="
(cd frontend && npm run test)

echo
echo "== Frontend production build =="
(cd frontend && npm run build)

echo
echo "All checks passed."
