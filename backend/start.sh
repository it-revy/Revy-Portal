#!/usr/bin/env bash
set -e

echo "=== Starting FastAPI runtime server (migrations run separately via migrate.sh) ==="
exec uvicorn app.main:app --host 0.0.0.0 --port "${PORT:-5000}"
