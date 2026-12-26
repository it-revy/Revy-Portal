# REVY Portal – Deployment Error Root Cause Analysis

## 1. Exact Error Observed

During Render deployment, FastAPI application startup failed in `lifespan()` (`backend/app/main.py`) with:

```text
RuntimeError: Schema migration required:

database revisions ['a8b9c0d1e2f3']
do not match expected Alembic head(s)
['c0d1e2f3a4b5']

in schema 'public'

missing head(s): ['c0d1e2f3a4b5'].
```

Followed by Uvicorn exiting:

```text
ERROR: Application startup failed. Exiting.
Exited with status 3.
```

## 2. Root Cause

1. **Pending Alembic migrations were not executed against the production PostgreSQL database before FastAPI started.**
   - Commit `7a6e536` (*"Quotation Implentaion with items details"*) introduced two new Alembic revisions:
     - `b9c0d1e2f3a4` (`backend/migrations/versions/b9c0d1e2f3a4_add_currency_to_accounts.py`)
     - `c0d1e2f3a4b5` (`backend/migrations/versions/c0d1e2f3a4b5_time_based_price_lists_and_opp_pricing.py`)
   - The live PostgreSQL database remained at revision `a8b9c0d1e2f3` in schema `public`.
   - `backend/Dockerfile` intentionally runs only Uvicorn (`CMD ["sh", "-c", "uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-5000}"]`) and delegates migrations to `backend/migrate.sh` via Render's `preDeployCommand`.
   - Because the Render Web Service either did not have `Pre-Deploy Command` (`sh /app/migrate.sh`) configured in the Render Dashboard (e.g., if the service was not synced as a Blueprint from `render.yaml`, or is on a Render plan without Pre-Deploy Command support) or lacked the required migration environment variables (`MIGRATION_DATABASE_URL`, `ALLOW_PRODUCTION_MIGRATIONS=true`), `migrate.sh` did not run prior to container startup.
   - When the new container booted, `verify_alembic_schema()` in `backend/app/core/database.py` detected the mismatch (`['a8b9c0d1e2f3']` vs `['c0d1e2f3a4b5']`) and aborted startup as designed.

2. **Secondary Hardening Gaps in `backend/migrate.sh`:**
   - Did not resolve its own directory (`cd "$SCRIPT_DIR"`), risking `alembic.ini` lookup failures if invoked from outside `/app` / `backend`.
   - Did not validate `ALLOW_PRODUCTION_MIGRATIONS=true` upfront when `ENVIRONMENT=production` (relying solely on `migrations/env.py` failing later).
   - Did not verify single-head graph integrity before upgrading or verify `alembic current` against the expected head after upgrading.

## 3. Repository Audit Summary

| Check | Finding |
|---|---|
| `backend/Dockerfile` | Runs Uvicorn only (`CMD`); copies `migrate.sh` and `start.sh` and sets `+x`. |
| `backend/start.sh` | Runs Uvicorn only; separate from migrations. |
| `backend/migrate.sh` | Uses `MIGRATION_DATABASE_URL`, sets `TARGET_SCHEMA=public` and `ALLOW_PUBLIC_SCHEMA_MIGRATION=true`, runs `alembic upgrade head`. |
| `render.yaml` | Defines `preDeployCommand: sh /app/migrate.sh` and `healthCheckPath: /api/health`; `DATABASE_URL`, `MIGRATION_DATABASE_URL`, `ALLOW_PRODUCTION_MIGRATIONS` are `sync: false` (must be set in Render Dashboard). |
| `backend/migrations/env.py` | Fail-closed guards for `ENVIRONMENT=production` (`ALLOW_PRODUCTION_MIGRATIONS=true`), `TARGET_SCHEMA` (`ALLOW_PUBLIC_SCHEMA_MIGRATION=true` for `public`), and `-pooler` rejection on isolated schemas. |
| `backend/app/main.py` | Calls `verify_alembic_schema(engine, target_schema=settings.TARGET_SCHEMA)` in `lifespan()`. |
| Alembic Head Count | Single head: `c0d1e2f3a4b5 (head)`. |
| Shell Script Line Endings | `migrate.sh` and `start.sh` both use LF (`\n`), no CRLF issues. |
