# Phase 4 — Database & Migration Verification Report

**Report Date:** 2026-12-05  
**Target Shared Development Database:** Neon PostgreSQL `18.7` (`ep-bold-mud-b5210bnt-pooler.c-7.us-east-2.aws.neon.tech/neondb`)  
**Current Alembic Head (Repository & Live Neon):** `f5a6b7c8d9e0` (`0` branches)

---

## 1. Alembic Revision Chain Verified

Linear revision chain from Phase 2/3 baseline (`a4b5c6d7e8f9`) to current head (`f5a6b7c8d9e0`):
1. `a4b5c6d7e8f9` — BMS beverage catalogue and consumption entries tables
2. `b1c2d3e4f5a6` — CRM Account structured addresses, reconciliation status, and hierarchy check
3. `c2d3e4f5a6b7` — CRM audit classification and append-only trigger (`trg_audit_logs_append_only`, `trg_audit_logs_provenance`)
4. `d3e4f5a6b7c8` — CRM quotation lifecycle, lineage, snapshots, and idempotency
5. `e4f5a6b7c8d9` — CRM PI legacy origin, nullable `quotation_id`, `ON DELETE RESTRICT`, immutability triggers (`trg_pi_*`, `trg_quotation_*`), and `SECURITY DEFINER` lifecycle functions
6. `f5a6b7c8d9e0` **(head)** — `breakfast_temporary_requests` table and `revy_app_user` privileges (`71/71` table parity)

No new Phase 4 Alembic migrations have been created because zero Phase 4 functional schema changes (`WP-4.1..WP-4.5`) are approved.

---

## 2. Live Neon PostgreSQL Empirical State (`2026-12-05`)

Read-only verification against Neon (`ep-bold-mud-b5210bnt-pooler.c-7.us-east-2.aws.neon.tech/neondb`) confirmed:
- **`alembic_version`:** `['f5a6b7c8d9e0']` (matches repository `alembic heads` and passes `verify_alembic_schema()`).
- **Tables & Ownership:** `71` tables in `public`, **100% (`71/71`) owned by `revy_migration_owner`**.
- **Public Schema ACL:** Owned by `revy_migration_owner`; `revy_app_user` holds `USAGE` only (`revy_app_user=U`), with `CREATE` revoked.
- **Dedicated Roles:**
  - `revy_migration_owner`: `NOSUPERUSER`, `NOCREATEDB`, `NOCREATEROLE`, `NOBYPASSRLS`, `LOGIN`
  - `revy_app_user`: `NOSUPERUSER`, `NOCREATEDB`, `NOCREATEROLE`, `NOBYPASSRLS`, `LOGIN`
  - `neondb_owner`: holds `CREATEDB`, `CREATEROLE`, `BYPASSRLS`, and membership in `revy_migration_owner` & `revy_app_user` (must **never** be used as permanent runtime credential).
- **Least-Privilege Table & Column Grants (`revy_app_user`):**
  - `71/71` tables carry explicit grants (e.g., `SELECT` only on `alembic_version`, `departments`, `files`, `crm_proforma_invoices*`; `SELECT, INSERT` on `audit_logs`; column-restricted `UPDATE` on `16` Draft columns of `crm_opportunity_quotations`).
- **Triggers & Routines:**
  - All `9/9` triggers enabled (`'O'`): `trg_audit_logs_append_only`, `trg_audit_logs_provenance`, `trg_pi_item_immutable`, `trg_pi_master_immutable`, `trg_pi_revision_immutable`, `trg_quotation_immutable`, `trg_quotation_insert_guard`, `trg_quotation_item_immutable`, `trg_quotation_transition_integrity`.
  - All `3/3` `SECURITY DEFINER` routines (`fn_activate_quotation`, `fn_deactivate_quotation`, `fn_reconcile_deactivate_pi`) grant `EXECUTE` to `revy_app_user`.
- **Active Data Presence (Critical Safety Finding):**
  - CRM tables (`accounts`, `leads`, `crm_opportunities`, `crm_opportunity_quotations`, `crm_proforma_invoices`) currently contain `0` rows.
  - Platform/BMS tables contain active records (`users=73`, `roles=6`, `employees=25`, `audit_logs=1326`, `breakfast_records=17`, `breakfast_temporary_requests=2`, `breakfast_money_transactions=27`, etc.).

---

## 3. Open Database Configuration Blocker (`BLK-01`)

| Setting | Required Production/Dev State | Current `backend/.env` State | Status |
|---|---|---|---|
| `DATABASE_URL` | `revy_app_user` on Neon pooler (`ep-bold-mud-b5210bnt-pooler.c-7.us-east-2.aws.neon.tech/neondb?sslmode=require`) | Uses **`neondb_owner`** (owner privileges) | **Blocked** *(Owner must configure `revy_app_user` password)* |
| `MIGRATION_DATABASE_URL` | `revy_migration_owner` on direct non-pooler (`ep-bold-mud-b5210bnt.c-7.us-east-2.aws.neon.tech/neondb?sslmode=require`) | **`NOT_SET`** (falls back to `DATABASE_URL`) | **Blocked** *(Owner must configure `revy_migration_owner` password)* |
| Runtime Startup Check | `uvicorn` booted as `revy_app_user`, verifying `SELECT current_user = 'revy_app_user'` and `verify_alembic_schema()` | `verify_alembic_schema()` passed read-only; live `revy_app_user` boot pending `.env` update | **Pending** |

---

## 4. Backup & Recovery Procedure (Neon PITR)

- **Snapshot Status:** No live Neon PITR snapshot ID has been captured or verified in this session (Neon console/API token not present in environment). **Do not execute any future Phase 4 DDL until a Neon PITR recovery timestamp / branch snapshot is captured.**
- **Mandatory Pre-Migration Procedure:**
  1. Capture Neon PITR branch/snapshot timestamp `T0` in Neon Console and verify an external `pg_dump -Fc` backup.
  2. Configure `MIGRATION_DATABASE_URL` (`revy_migration_owner`, direct non-pooler) and `DATABASE_URL` (`revy_app_user`, pooler) in `backend/.env`.
  3. Rehearse upgrade + downgrade on an isolated `test_p3_<12hex>` PostgreSQL schema before running `backend/migrate.sh` (`ALLOW_PUBLIC_SCHEMA_MIGRATION=true alembic upgrade head`).
  4. **Rollback:** Redeploy prior application image and restore Neon PITR snapshot `T0` (never run destructive `alembic downgrade` over live transactional records).
