#!/bin/sh
set -eu

# Resolve backend root directory regardless of caller's working directory
SCRIPT_DIR="$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)"
cd "$SCRIPT_DIR"

# Resolve Python interpreter (Linux Docker PATH or Windows Git Bash venv)
if [ -x "./venv/Scripts/python.exe" ]; then
  PYTHON_BIN="./venv/Scripts/python.exe"
elif command -v python >/dev/null 2>&1; then
  PYTHON_BIN="python"
elif command -v python3 >/dev/null 2>&1; then
  PYTHON_BIN="python3"
else
  echo "ERROR: Python interpreter not found." >&2
  exit 2
fi

if [ -z "${MIGRATION_DATABASE_URL:-}" ]; then
  echo "ERROR: MIGRATION_DATABASE_URL must be set to revy_migration_owner credentials." >&2
  exit 3
fi

ENV_LOWER="$(printf '%s' "${ENVIRONMENT:-}" | tr '[:upper:]' '[:lower:]')"
if [ "$ENV_LOWER" = "production" ] || [ "$ENV_LOWER" = "prod" ]; then
  if [ "${ALLOW_PRODUCTION_MIGRATIONS:-}" != "true" ]; then
    echo "ERROR: ENVIRONMENT=${ENVIRONMENT} requires ALLOW_PRODUCTION_MIGRATIONS=true to run migrations." >&2
    exit 3
  fi
fi

export TARGET_SCHEMA="${TARGET_SCHEMA:-public}"
export ALLOW_PUBLIC_SCHEMA_MIGRATION="${ALLOW_PUBLIC_SCHEMA_MIGRATION:-true}"

# Verify single Alembic head and capture expected head revision
EXPECTED_HEAD="$("$PYTHON_BIN" -c "
from alembic.config import Config
from alembic.script import ScriptDirectory
cfg = Config('alembic.ini')
heads = ScriptDirectory.from_config(cfg).get_heads()
if len(heads) != 1:
    raise SystemExit(f'ERROR: Expected single Alembic head, found {heads}')
print(heads[0])
")"

echo "=== Running dedicated Alembic release migrations (target_schema=${TARGET_SCHEMA}, expected_head=${EXPECTED_HEAD}) ==="
"$PYTHON_BIN" -m alembic upgrade head

# Verify database reached expected Alembic head
CURRENT_OUTPUT="$("$PYTHON_BIN" -m alembic current 2>&1)"
echo "$CURRENT_OUTPUT"
case "$CURRENT_OUTPUT" in
  *"${EXPECTED_HEAD}"*)
    echo "=== Migration verification passed: database is at head ${EXPECTED_HEAD} ==="
    ;;
  *)
    echo "ERROR: Post-migration verification failed. Expected head ${EXPECTED_HEAD}, got: ${CURRENT_OUTPUT}" >&2
    exit 7
    ;;
esac
