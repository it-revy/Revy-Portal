# REVY Portal – Render Deployment Guide

## 1. Render Service Architecture

- **Runtime:** Docker (`backend/Dockerfile`, root directory `backend`)
- **Pre-Deploy Command (Migrations):** `sh /app/migrate.sh`
- **Start Command (Application):** `uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-5000}` (Dockerfile `CMD`)
- **Health Check Path:** `/api/health`

Migrations are executed **once per deployment** in the Render Pre-Deploy step before the new web container starts. Uvicorn workers never execute DDL or migrations at runtime.

## 2. Required Render Dashboard Configuration

Verify the following in **Render Dashboard -> `revy-portal-backend` -> Settings & Environment**:

### Build & Deploy Settings
- **Root Directory:** `backend`
- **Dockerfile Path:** `./Dockerfile`
- **Pre-Deploy Command:** `sh /app/migrate.sh`
  > **Note:** Render Pre-Deploy Commands require a paid Web Service plan (Starter or above). If using a Free tier service where Pre-Deploy Command is unavailable, run `backend/migrate.sh` manually from an authorized operator environment or CI job against `MIGRATION_DATABASE_URL` *before* triggering the Render deploy.
- **Health Check Path:** `/api/health`

### Required Environment Variables
| Variable | Value / Requirement |
|---|---|
| `ENVIRONMENT` | `production` |
| `DEBUG` | `false` |
| `TARGET_SCHEMA` | `public` |
| `ALLOW_PUBLIC_SCHEMA_MIGRATION` | `true` |
| `ALLOW_PRODUCTION_MIGRATIONS` | `true` (required for `migrate.sh` / `env.py` production guard) |
| `DATABASE_URL` | Least-privilege runtime URL (`revy_app_user`, pooler endpoint, `?sslmode=require`) |
| `MIGRATION_DATABASE_URL` | Migration-owner URL (`revy_migration_owner`, direct non-pooler endpoint, `?sslmode=require`) |
| `JWT_SECRET` | Strong random secret (`>= 32` characters) |
| `CORS_ORIGINS` | Explicit production frontend origin(s), comma-separated or JSON array |

## 3. Pre-Migration Production Safety Checklist

1. **Verify Backup:** Confirm a recent recoverable PostgreSQL snapshot/backup exists in your database provider (Neon/Supabase) before running migrations.
2. **Verify Target Database:** Confirm `DATABASE_URL` and `MIGRATION_DATABASE_URL` point to the same production database (never print credentials).
3. **Verify Current Revision (Read-Only):**
   ```bash
   python backend/scripts/diagnose_db.py
   ```
4. **Deploy / Run Migration:**
   - Trigger a Render deploy (with `Pre-Deploy Command: sh /app/migrate.sh`), **or**
   - If running as a one-off migration job prior to deploy:
     ```bash
     cd backend
     ENVIRONMENT=production ALLOW_PRODUCTION_MIGRATIONS=true TARGET_SCHEMA=public ALLOW_PUBLIC_SCHEMA_MIGRATION=true sh ./migrate.sh
     ```

## 4. Post-Deployment Verification

Confirm in Render deploy logs:
- Pre-Deploy log shows:
  - `=== Running dedicated Alembic release migrations (target_schema=public, expected_head=c0d1e2f3a4b5) ===`
  - `Running upgrade a8b9c0d1e2f3 -> b9c0d1e2f3a4`
  - `Running upgrade b9c0d1e2f3a4 -> c0d1e2f3a4b5`
  - `=== Migration verification passed: database is at head c0d1e2f3a4b5 ===`
- Application startup log shows:
  - `Verified PostgreSQL Alembic schema revision(s): ['c0d1e2f3a4b5']`
- Render health check `/api/health` returns HTTP `200` (`{"success": true, "status": "healthy", "database": "connected"}`).
