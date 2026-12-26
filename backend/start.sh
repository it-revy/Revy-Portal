#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)"
cd "$SCRIPT_DIR"

echo "=== Starting REVY Portal backend startup sequence ==="

# Always run dedicated Alembic migrations before starting FastAPI.
# Because set -euo pipefail is active, any migration guard failure or Alembic
# error aborts startup immediately instead of starting Uvicorn with a stale schema.
./migrate.sh

echo "=== Starting FastAPI runtime server ==="
exec uvicorn app.main:app --host 0.0.0.0 --port "${PORT:-5000}"
