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

echo "=== Initializing Alembic migration runner ==="

if [ -z "${MIGRATION_DATABASE_URL:-}" ]; then
  echo "ERROR: MIGRATION_DATABASE_URL is not set. Dedicated migration-owner credentials are required (never falls back to DATABASE_URL)." >&2
  exit 3
fi

ENV_LOWER="$(printf '%s' "${ENVIRONMENT:-}" | tr '[:upper:]' '[:lower:]')"
if [ "$ENV_LOWER" = "production" ] || [ "$ENV_LOWER" = "prod" ]; then
  if [ "${ALLOW_PRODUCTION_MIGRATIONS:-}" != "true" ]; then
    echo "ERROR: ENVIRONMENT=${ENVIRONMENT} requires ALLOW_PRODUCTION_MIGRATIONS=true to execute production migrations." >&2
    exit 3
  fi
fi

export TARGET_SCHEMA="${TARGET_SCHEMA:-public}"
export ALLOW_PUBLIC_SCHEMA_MIGRATION="${ALLOW_PUBLIC_SCHEMA_MIGRATION:-true}"

# Log redacted target URL (never exposes username, password, or query parameters)
REDACTED_TARGET="$("$PYTHON_BIN" -c "
import os
from urllib.parse import urlparse
url = (os.environ.get('MIGRATION_DATABASE_URL') or '').strip()
if url.startswith('postgres://'):
    url = url.replace('postgres://', 'postgresql://', 1)
p = urlparse(url)
print(f'{p.scheme or \"unknown\"}://{p.hostname or \"unknown\"}/{p.path.lstrip(\"/\") or \"unknown\"}')
")"
echo "=== Selected migration target: ${REDACTED_TARGET} (environment=${ENVIRONMENT:-unset}, target_schema=${TARGET_SCHEMA}) ==="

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

echo "=== Running dedicated Alembic release migrations (expected_head=${EXPECTED_HEAD}) ==="
if ! "$PYTHON_BIN" -m alembic upgrade head; then
  echo "ERROR: Alembic upgrade head failed against ${REDACTED_TARGET}. Aborting startup." >&2
  exit 6
fi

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
