# REVY Portal – Final Deployment Audit

## 1. Executive Summary

REVY Portal is deployed on **Render Free** (`runtime: docker`, `rootDir: backend`) backed by **Supabase PostgreSQL**. Application startup currently fails with:

```text
RuntimeError: Schema migration required:
database revisions ['a8b9c0d1e2f3'] do not match expected Alembic head(s) ['c0d1e2f3a4b5']
in schema 'public' (missing head(s): ['c0d1e2f3a4b5']).
```

Because **Render Free** does not support `preDeployCommand`, migrations cannot run automatically during Render deployment. The latest application code (`c0d1e2f3a4b5`) is running against a Supabase database still at `a8b9c0d1e2f3`.

## 2. Complete Repository Audit Findings

| Component | Status | Findings |
|---|---|---|
| `backend/Dockerfile` | Verified | Multi-stage Python 3.10-slim image; copies `migrate.sh` and `start.sh` (`+x`), runs Uvicorn only (`CMD`). Does not run migrations during Docker build or worker startup. |
| `backend/start.sh` | Verified | Starts Uvicorn on `0.0.0.0:${PORT:-5000}`; no migrations in runtime startup. |
| `backend/migrate.sh` | Hardened | POSIX `sh` script (`set -eu`); resolves `backend/` cwd, detects Python (Linux Docker or Windows Git Bash venv), validates `MIGRATION_DATABASE_URL` and `ALLOW_PRODUCTION_MIGRATIONS=true`, checks single Alembic head, runs `alembic upgrade head`, and verifies `alembic current` matches `c0d1e2f3a4b5`. |
| `backend/alembic.ini` | Verified | `script_location = migrations`, `prepend_sys_path = .`. |
| `backend/migrations/env.py` | Verified | Enforces fail-closed guards for `ENVIRONMENT=production` (`ALLOW_PRODUCTION_MIGRATIONS=true`), `TARGET_SCHEMA=public` (`ALLOW_PUBLIC_SCHEMA_MIGRATION=true`), and `-pooler` rejection on isolated schemas. |
| `render.yaml` | Updated | Set `plan: free` and removed unsupported `preDeployCommand` (with explicit note that migrations run manually from Windows before deploying to Render Free). |
| `backend/app/main.py` | Verified | Calls `verify_alembic_schema(engine, target_schema=settings.TARGET_SCHEMA)` in `lifespan()`. Must NOT be bypassed. |
| Alembic Migration Chain | Verified | Single head `c0d1e2f3a4b5`; linear path from live DB `a8b9c0d1e2f3` → `b9c0d1e2f3a4` → `c0d1e2f3a4b5`. |
| `pg_dump` on Windows 11 | Not Installed | `pg_dump` is not currently installed on this Windows 11 host; `backend/scripts/backup_pg.ps1` supports `pg_dump` once PostgreSQL client tools are installed (or use Supabase Dashboard backup/Docker `pg_dump`). |
| Git Bash on Windows 11 | Installed | `C:\Program Files\Git\bin\bash.exe` is present. |

## 3. Supabase PostgreSQL Compatibility Notes

- **IPv4 vs IPv6:** Supabase direct hosts (`db.<ref>.supabase.co:5432`) are IPv6-only unless the IPv4 add-on is enabled. On IPv4-only networks (including Render Free and many Windows home/office networks), use the **Supabase Session Pooler** endpoint (`aws-0-<region>.pooler.supabase.com:5432`) for both `DATABASE_URL` and `MIGRATION_DATABASE_URL` when migrating schema `public`.
- **SSL:** Include `?sslmode=require` on both `DATABASE_URL` and `MIGRATION_DATABASE_URL`.
- **Data Preservation:** Both pending migrations (`b9c0d1e2f3a4` and `c0d1e2f3a4b5`) add nullable columns or columns with explicit `server_default` (`'0.0'`, `'INR'`). Existing customer (`accounts`) and pricing (`crm_price_lists`, `crm_opportunities`, `crm_opportunity_items`) records are preserved without modification.
