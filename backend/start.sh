#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)"
cd "$SCRIPT_DIR"

# Run Alembic release migrations before starting FastAPI when MIGRATION_DATABASE_URL is configured
# (and ALLOW_PRODUCTION_MIGRATIONS=true in production).
if [ -n "${MIGRATION_DATABASE_URL:-}" ]; then
  ENV_LOWER="$(printf '%s' "${ENVIRONMENT:-}" | tr '[:upper:]' '[:lower:]')"
  if [ "$ENV_LOWER" != "production" ] && [ "$ENV_LOWER" != "prod" ] || [ "${ALLOW_PRODUCTION_MIGRATIONS:-}" = "true" ]; then
    echo "=== Running Alembic release migrations before startup ==="
    ./migrate.sh
  else
    echo "=== Skipping startup migrations (ENVIRONMENT=${ENVIRONMENT}; set ALLOW_PRODUCTION_MIGRATIONS=true to enable) ==="
  fi
fi

echo "=== Starting FastAPI runtime server ==="
exec uvicorn app.main:app --host 0.0.0.0 --port "${PORT:-5000}"
