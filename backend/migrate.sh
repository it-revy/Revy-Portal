#!/usr/bin/env bash
set -e

if [ -z "${MIGRATION_DATABASE_URL:-}" ]; then
  echo "ERROR: MIGRATION_DATABASE_URL must be set to revy_migration_owner credentials." >&2
  exit 1
fi

export TARGET_SCHEMA="${TARGET_SCHEMA:-public}"
export ALLOW_PUBLIC_SCHEMA_MIGRATION="${ALLOW_PUBLIC_SCHEMA_MIGRATION:-true}"

echo "=== Running dedicated Alembic release migrations (target_schema=${TARGET_SCHEMA}) ==="
exec python -m alembic upgrade head
