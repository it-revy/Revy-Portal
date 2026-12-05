# REVY Portal — Phase 4 Database Owner Handover & Runtime Configuration Request

**Document ID:** `PHASE4_DB_OWNER_HANDOVER`  
**Date:** 2026-12-05  
**Target Environment:** Neon PostgreSQL `18.7` — Database `neondb`  
**Blocker Reference:** `BLK-01` / `EXT-01` (`WP-4.0` Database & Runtime Closure)  
**Target Action Owner:** Database Owner  

> [!CAUTION]
> **Security Policy:** Do **NOT** share database passwords or complete connection strings containing credentials over email, WhatsApp, chat messages, or documentation files. Update `backend/.env` directly through the approved secure configuration process.

---

## 1. Current Verified Neon State *(No Schema Changes Required)*

Read-only verification executed against live Neon PostgreSQL `18.7` on `2026-12-05` confirmed that database provisioning and migrations are already in their target Phase 3 / Phase 4 baseline state:

- **Alembic Revision:** `f5a6b7c8d9e0` (`0` branches)
- **Schema Inventory:** `71/71` tables in `public`, all owned by `revy_migration_owner`
- **Database Roles Present:** `revy_migration_owner` and `revy_app_user` (`NOSUPERUSER NOCREATEDB NOCREATEROLE NOBYPASSRLS LOGIN`)
- **Least-Privilege Application Grants:** `revy_app_user` holds explicit table grants across `71` tables plus column-restricted `UPDATE` on `16` columns of `crm_opportunity_quotations`
- **Triggers & Routines:** `9/9` lifecycle/immutability triggers enabled (`'O'`); `3/3` `SECURITY DEFINER` routines (`fn_activate_quotation`, `fn_deactivate_quotation`, `fn_reconcile_deactivate_pi`) grant `EXECUTE` to `revy_app_user`
- **Active Production/Dev Data Preserved:** CRM tables contain `0` rows, while platform/BMS tables hold active records (`users=73`, `roles=6`, `employees=25`, `audit_logs=1326`, `breakfast_records=17`, `breakfast_temporary_requests=2`)

**Open Gap (`BLK-01`):** Inspection of `backend/.env` confirms that `DATABASE_URL` is still configured with privileged user `neondb_owner`, and `MIGRATION_DATABASE_URL` is unset.

---

## 2. Required Configuration Changes (`backend/.env`)

Please configure the following two variables in `backend/.env` using the approved secure secrets channel:

### 2.1 Application Runtime Connection — `DATABASE_URL`

| Parameter | Required Value |
|---|---|
| **Environment Variable** | `DATABASE_URL` |
| **Database User** | `revy_app_user` |
| **Host (Neon Pooler)** | `ep-bold-mud-b5210bnt-pooler.c-7.us-east-2.aws.neon.tech` |
| **Database** | `neondb` |
| **SSL Mode** | `require` (`?sslmode=require`) |

> [!NOTE]
> `Settings.validate_production_security()` in [config.py](file:///c:/Users/kavav/OneDrive/Desktop/REVY/Revy_Portal/backend/app/core/config.py) enforces fail-closed startup in production/staging if `DATABASE_URL` uses `neondb_owner`, `revy_migration_owner`, or `postgres@localhost`.

### 2.2 Database Migration Connection — `MIGRATION_DATABASE_URL`

| Parameter | Required Value |
|---|---|
| **Environment Variable** | `MIGRATION_DATABASE_URL` |
| **Database User** | `revy_migration_owner` |
| **Host (Neon Direct Non-Pooler)** | `ep-bold-mud-b5210bnt.c-7.us-east-2.aws.neon.tech` |
| **Database** | `neondb` |
| **SSL Mode** | `require` (`?sslmode=require`) |

---

## 3. Mandatory Neon PITR Recovery Point (`T0`)

Before any database-changing operation, future Alembic migration, or live UAT write test is run on `neondb`:

1. Capture a **Neon PITR (Point-in-Time Recovery) timestamp / recovery bookmark (`T0`)** (or pre-Phase-4 restore snapshot) via the Neon Console.
2. Record the exact UTC timestamp and confirmation ID in the sign-off section below (without recording any credentials).

---

## 4. Handover Confirmation & Post-Handover Verification Plan

Once you confirm that `backend/.env` has been updated securely and `T0` has been recorded, Engineering will execute the final `WP-4.0` runtime verification checks against Neon:

1. **FastAPI Runtime Connectivity & Identity Check:** Boot the FastAPI server against Neon and verify `SELECT current_user = 'revy_app_user'` and `GET /api/v1/health` returns HTTP `200`.
2. **Alembic Readiness Check:** Verify `verify_alembic_schema()` returns `['f5a6b7c8d9e0']` and confirm `MIGRATION_DATABASE_URL` resolves to `revy_migration_owner` without applying unapproved schema changes.
3. **Startup Seeding & ACL Check:** Confirm `ensure_roles_and_permissions()` and `ensure_modules_and_memberships()` execute cleanly under `revy_app_user` privileges.
4. **Live-Neon Browser E2E Verification:** Complete interactive browser verification against the live Neon-backed stack and close `BLK-01` in [PHASE4_MASTER_EXECUTION_TRACKER.md](file:///c:/Users/kavav/OneDrive/Desktop/REVY/Revy_Portal/docs/phase4/PHASE4_MASTER_EXECUTION_TRACKER.md).

---

## 5. Database Owner Confirmation Sign-Off

| Check Item | Confirmation (`Yes` / `Pending`) | Timestamp / Reference (No Passwords) | Confirmed By |
|---|---|---|---|
| `DATABASE_URL` updated to `revy_app_user` (pooler, `sslmode=require`) in `backend/.env` | `Pending` | | |
| `MIGRATION_DATABASE_URL` updated to `revy_migration_owner` (direct, `sslmode=require`) in `backend/.env` | `Pending` | | |
| Neon PITR Recovery Point (`T0`) captured and verified on `neondb` | `Pending` | | |
| Ready for Engineering to run `WP-4.0` FastAPI startup & Alembic verification | `Pending` | | |
