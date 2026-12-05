# Phase 3 — Deployment & Cutover Readiness Runbook

**Deployment Readiness Distinction:**
- Local Implementation, Alembic Migration Chain (`f5a6b7c8d9e0`), Runtime Separation, Oxlint & Vite Build: **`VERIFIED_LOCAL`**
- PostgreSQL 18.6 Role Separation (`71/71` Tables), Security Triggers & Backup/Restore Parity: **`VERIFIED_POSTGRESQL`**
- Interactive Chrome DevTools E2E Validation: **`NOT_VERIFIED`** (`DevToolsActivePort ENOENT`)
- Shared Neon Cutover Execution (`ep-bold-mud-b5210bnt*`): **`BLOCKED_SHARED_NEON`** (`REQUIRES_OWNER_APPROVAL`)

---

## 1. Runtime & Migration Separation Verified (`Workstream D`)

- **Application Boot (`backend/start.sh`):** Starts Uvicorn without executing schema DDL or `alembic upgrade`.
- **Dedicated Migration Step (`backend/migrate.sh`):** Runs `alembic upgrade head` strictly using privileged `MIGRATION_DATABASE_URL` (`revy_migration_owner`).
- **Startup Guard (`backend/app/core/database.py`):** `init_db()` refuses execution on PostgreSQL (`RuntimeError: DDL PROHIBITED AT RUNTIME`), and `verify_alembic_schema()` validates `['f5a6b7c8d9e0']` read-only using `revy_app_user`.

---

## 2. Mandatory Authorized Neon Cutover Checklist (`REQUIRES_OWNER_APPROVAL`)

> [!CAUTION]
> **Shared Neon remains strictly untouched (`BLOCKED_SHARED_NEON`).** Execute the sequence below **only** after explicit database owner authorization and Neon PITR backup:

1. **Snapshot & Backup Gate:** Create a Neon PITR branch snapshot + external `pg_dump -Fc` backup prior to DDL.
2. **Legacy Data Pre-Flight Check (Read-Only):** Confirm no duplicate active quotations, conflicting legacy PI numbers, or invalid Account hierarchy loops exist in target Neon data.
3. **Role Provisioning:** Execute [backend/scripts/provision_db_roles.sql](file:///c:/Users/kavav/OneDrive/Desktop/REVY/Revy_Portal/backend/scripts/provision_db_roles.sql) with production-grade passwords (`revy_migration_owner` + `revy_app_user`). Configure `MIGRATION_DATABASE_URL` (direct non-pooler `revy_migration_owner`) and `DATABASE_URL` (`revy_app_user`).
4. **Migration Upgrade (`a4b5c6d7e8f9 -> f5a6b7c8d9e0`):** Run `backend/migrate.sh` with explicit `ALLOW_PUBLIC_SCHEMA_MIGRATION=true` authorization; confirm `breakfast_temporary_requests` idempotent verification/grants (`71/71` tables), `9` enabled triggers (`tgenabled='O'`), and `3` `SECURITY DEFINER` routines.
5. **Interactive E2E & Smoke Verification:** Boot backend (`start.sh`) as `revy_app_user`, deploy `frontend/dist/`, and execute browser E2E (`Chrome DevTools`) + smoke checks before declaring production deployment complete.
6. **Rollback Procedure:** Redeploy prior app image + restore pre-cutover Neon PITR snapshot `T` (do not run destructive `alembic downgrade` over live Phase 3 commercial transactions).
