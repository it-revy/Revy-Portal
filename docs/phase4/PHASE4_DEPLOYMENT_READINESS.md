# Phase 4 — Deployment & Cutover Readiness

**Assessment Date:** 2026-12-05  
**Deployment Verdict:** **`NOT_READY_FOR_PHASE4_DEPLOYMENT`** *(Phase 3 schema is present on Neon at `f5a6b7c8d9e0`, but `backend/.env` runtime credentials are still `neondb_owner`, `MIGRATION_DATABASE_URL` is unset, and Phase 4 functional scope is unapproved.)*

---

## 1. Environment & Secrets Checklist

| Item | Target Requirement | Current Status | Action Required |
|---|---|---|---|
| `DATABASE_URL` (`backend/.env`) | Least-privilege `revy_app_user` on Neon pooler (`sslmode=require`) | **Blocked** (currently `neondb_owner`) | Database Owner replaces with permanent `revy_app_user` credentials (never print/commit secrets). |
| `MIGRATION_DATABASE_URL` (`backend/.env`) | `revy_migration_owner` on Neon direct non-pooler (`ep-bold-mud-b5210bnt.c-7.us-east-2.aws.neon.tech/neondb?sslmode=require`) | **Blocked** (currently unset) | Database Owner adds `MIGRATION_DATABASE_URL` for `backend/migrate.sh` & Alembic. |
| `JWT_SECRET` (`backend/.env`) | >= 32-char random secret; fail closed in prod/staging | **Implemented & Verified** (`len=60` in `.env`; `Settings.validate_production_security()` enforced in `main.py` lifespan) | Keep strong secret in deployment env vars. |
| `ENVIRONMENT` (`backend/.env`) | Explicit `development` / `staging` / `production` | Unset (defaults to `development`) | Set explicitly per deployment environment. |
| Frontend Build (`frontend/dist/`) | Clean Vite bundle (`0` errors) | **Verified** (`2036` modules in `7.62s`, `0` lint errors) | Rebuild on any Phase 4 UI change (`VITE_API_URL` configured per target environment). |

---

## 2. Deployment & Rollback Runbook (`WP-4.0` Runtime Hardening)

### Pre-Deployment Verification
1. Capture Neon PITR snapshot `T0` (protecting existing `73` users, `1,326` audit logs, and BMS records).
2. Update `backend/.env` with permanent `revy_app_user` (`DATABASE_URL`) and `revy_migration_owner` (`MIGRATION_DATABASE_URL`).
3. Verify `alembic current` (using `MIGRATION_DATABASE_URL` + `ALLOW_PUBLIC_SCHEMA_MIGRATION=true`) equals `f5a6b7c8d9e0`.
4. Start backend via [start.sh](file:///c:/Users/kavav/OneDrive/Desktop/REVY/Revy_Portal/backend/start.sh) (`uvicorn app.main:app`) and confirm:
   - `GET /api/v1/health` returns `200` (`{"status":"healthy","database":"connected"}`).
   - Startup log confirms `Verified PostgreSQL Alembic schema revision(s): ['f5a6b7c8d9e0']`.
   - `SELECT current_user` on runtime pool returns `revy_app_user`.
   - `ensure_roles_and_permissions()` and `ensure_modules_and_memberships()` complete with `0` permission errors.

### Smoke Tests (Post-Boot)
- `GET /api/v1/health` -> `200 OK`
- `POST /api/v1/auth/login` -> `200 OK` + valid JWT
- `GET /api/v1/audit-logs` (as BMS/IT Admin) -> excludes `application='CRM'`
- `GET /api/v1/crm/audit-logs` (as `IT_ADMIN` without `CRM_ADMIN`) -> `403`; (as explicit `CRM_ADMIN`) -> `200`
- `POST /api/v1/crm/proforma-invoices` -> `403 DIRECT_PI_MUTATION_DISABLED`

### Rollback Procedure
- **Config Rollback:** Restore previous `.env` / app container image; restart `uvicorn`.
- **Schema Rollback (Future Phase 4 Migrations):** Restore Neon PITR snapshot `T0`; do not execute destructive `alembic downgrade` over live transactional records.

---

## 3. Release Notes (Current Baseline)
- Phase 3 commercial lifecycle (`P3-DEC-01..07`), bidirectional audit segregation, structured Account addresses, and `breakfast_temporary_requests` (`f5a6b7c8d9e0`) are present on Neon (`71/71` tables, `0` CRM rows, active BMS data).
- Phase 4 functional features (LIMS, IMS, Consultancy activation, Statutory Billing, Revenue Snapshots) remain locked pending business approval and `WP-4.0` `.env` credential switch.
