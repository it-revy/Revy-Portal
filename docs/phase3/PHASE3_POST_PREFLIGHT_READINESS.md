# PHASE 3: POST-`P3-T00-PRE` DATA & SECURITY READINESS ASSESSMENT

**Document ID:** `PHASE3_POST_PREFLIGHT_READINESS.md`  
**Phase:** Phase 3 — Read-Only Readiness Investigation Following `P3-T00-PRE`  
**Wave 1 Status:** **ON HOLD** (Documentation preparation only; zero SQL executed, zero DB changes, zero code changes)

---

## 1. Audit Migration Eligibility Analysis (`Migration 2` Step 2B-1 & Step 2B-2)

Based strictly on the `P3-T00-PRE` read-only snapshot (`audit_logs = 1,325` rows, all `application = 'BREAKFAST'`) and canonical SQL in [PHASE2_MIGRATION_PLAN.md](file:///c:/Users/kavav/OneDrive/Desktop/REVY/Revy_Portal/docs/phase2/PHASE2_MIGRATION_PLAN.md#L40-L82) under `P3-DEC-03` Option A (no action-only inference):

### 1.1 Per-Pair Breakdown Across All 15 Step 2B-1 Eligible Pairs & Remaining Rows

| Action | Canonical `entity_type` & Table | Total `audit_logs` Rows | Non-Null `target_record_id` | Matching Target in Canonical Table | Updated to `'CRM'` | Remain `'BREAKFAST'` | Exclusion Reason / Verification Status |
|---|---|---|---|---|---|---|---|
| `CRM_ACCOUNT_CREATED` | `ACCOUNT` (`accounts`) | `81` | `81` | **`0`** (`accounts` = `0` rows observed) | **`0`** | **`81`** | Target `accounts` rows missing/deleted in `neondb`; `EXISTS` fails conservatively |
| `CRM_ACCOUNT_UPDATED` | `ACCOUNT` (`accounts`) | `0` | `0` | `0` | `0` | `0` | No rows in `audit_logs` |
| `CRM_CONTACT_CREATED` | `CONTACT` (`contacts`) | `93` | `93` | **Pending direct `EXISTS` query (`contacts`)** *(0 if `contacts` empty; `0..93`)* | **Unverified (`0..93`)** | **Pending (`0..93`)** | `contacts` was not directly queried in `P3-T00-PRE`; prompt states `contacts = 0`, which would yield `0` updated / `93` unchanged — must confirm with read-only `EXISTS` |
| `CRM_CONTACT_UPDATED` | `CONTACT` (`contacts`) | `0` | `0` | `0` | `0` | `0` | No rows in `audit_logs` |
| `CRM_LEAD_CREATED` | `LEAD` (`leads`) | `142` | `142` | **Pending direct `EXISTS` query (`leads`)** *(0 if `leads` empty; `0..142`)* | **Unverified (`0..142`)** | **Pending (`0..142`)** | `leads` was not directly queried in `P3-T00-PRE`; prompt states `leads = 0`, which would yield `0` updated / `142` unchanged — must confirm with read-only `EXISTS` |
| `CRM_LEAD_REASSIGNED` | `LEAD` (`leads`) | `1` | `1` | **Pending (`leads` `EXISTS`: `0..1`)** | **Unverified (`0..1`)** | **Pending (`0..1`)** | Same as `CRM_LEAD_CREATED` |
| `CRM_LEAD_STATUS_CHANGED` | `LEAD` (`leads`) | `12` | `12` | **Pending (`leads` `EXISTS`: `0..12`)** | **Unverified (`0..12`)** | **Pending (`0..12`)** | Same as `CRM_LEAD_CREATED` |
| `CRM_LEAD_QUALIFIED` | `LEAD` (`leads`) | `1` | `1` | **Pending (`leads` `EXISTS`: `0..1`)** | **Unverified (`0..1`)** | **Pending (`0..1`)** | Same as `CRM_LEAD_CREATED` |
| `CRM_LEAD_DISQUALIFIED` | `LEAD` (`leads`) | `0` | `0` | `0` | `0` | `0` | No rows in `audit_logs` |
| `CRM_COMMUNICATION_LOGGED` | `COMMUNICATION` (`lead_communications`) | `27` | `27` | **`0`** (`lead_communications` = `0` rows observed) | **`0`** | **`27`** | Target `lead_communications` rows missing/deleted in `neondb`; `EXISTS` fails conservatively |
| `CRM_OPPORTUNITY_CREATED` | `OPPORTUNITY` (`crm_opportunities`) | `0` | `0` | `0` | `0` | `0` | No rows in `audit_logs` |
| `CRM_PROFORMA_INVOICE_EDITED` | `PROFORMA_INVOICE` (`crm_proforma_invoices`) | `0` | `0` | `0` (`crm_proforma_invoices` = `0` rows observed) | `0` | `0` | No rows in `audit_logs` |
| `CRM_USER_ACCESS_GRANTED` | `CRM_USER` (`users`) | `16` | `13` (`3` `NULL`) | **Pending direct `EXISTS` query (`users`: `0..13`)** | **Unverified (`0..13`)** | **`3` guaranteed + `0..13`** | `3` rows excluded for `target_record_id IS NULL`; `13` depend on `EXISTS (SELECT 1 FROM users u WHERE u.id = audit_logs.target_record_id)` |
| `CRM_USER_ACCESS_REVOKED` | `CRM_USER` (`users`) | `15` | `12` (`3` `NULL`) | **Pending direct `EXISTS` query (`users`: `0..12`)** | **Unverified (`0..12`)** | **`3` guaranteed + `0..12`** | `3` rows excluded for `target_record_id IS NULL`; `12` depend on `users` `EXISTS` query |
| `CRM_USER_ROLE_CHANGED` | `CRM_USER` (`users`) | `8` | `6` (`2` `NULL`) | **Pending direct `EXISTS` query (`users`: `0..6`)** | **Unverified (`0..6`)** | **`2` guaranteed + `0..6`** | `2` rows excluded for `target_record_id IS NULL`; `6` depend on `users` `EXISTS` query |
| **Group B (`60` pairs, `UNVERIFIED`)** | Various (`NULL_RECORD_ID`) | `1` (`CRM_NURTURING_ACTIVITY_COMPLETED`; `0` for other `59`) | `0` | `0` | **`0`** | **`1`** | `CRM_NURTURING_ACTIVITY_COMPLETED` has `target_record_id = NULL` (`entity_type = NULL` -> fails `P3-DEC-03`) |
| **Non-CRM Actions** | N/A | `928` | N/A | `0` | **`0`** | **`928`** | Outside `verified_crm_audit_map` (`BREAKFAST` / auth / employee / platform actions) |

**Aggregate Outcome Range on Existing `1,325` Rows:**
- **Guaranteed Unchanged (`'BREAKFAST'`):** Minimum **`1,045`** rows (`928` non-CRM + `81` `CRM_ACCOUNT_CREATED` + `27` `CRM_COMMUNICATION_LOGGED` + `8` `NULL`-ID `CRM_USER_*` + `1` `CRM_NURTURING_ACTIVITY_COMPLETED`).
- **Pending Read-Only `EXISTS` Verification (`280` rows max):** `93` (`contacts`) + `156` (`leads`) + `31` (`users`). If `contacts` and `leads` contain `0` rows (matching the empty `accounts`/`lead_communications` tables), **at most `0..31` `CRM_USER_*` rows** matching surviving `users` rows will transition to `'CRM'`. Zero action-only inference is permitted.

---

## 2. Neon Database Target Confirmation & Verification Gaps

- **Observed Configuration Evidence (`backend/.env` Redacted):**
  - Target: `postgresql://ep-bold-mud-b5210bnt-pooler.c-7.us-east-2.aws.neon.tech/neondb`, `ENVIRONMENT` unset (`"development"`).
  - Connected `P3-T00-PRE` engine: PostgreSQL `18.7`, database `neondb`, owner `neondb_owner`, Alembic revision `a4b5c6d7e8f9`.
- **Conflicting Historical References in Repo:**
  - [env.py](file:///c:/Users/kavav/OneDrive/Desktop/REVY/Revy_Portal/backend/migrations/env.py#L23-L37) references stale `ep-silent-sound-b49uucbd*` as the *"authorized testing environment"* (written before `.env` changed), whereas [.gsd/STATE.md](file:///c:/Users/kavav/OneDrive/Desktop/REVY/Revy_Portal/.gsd/STATE.md#L48) described `ep-silent-sound-b49uucbd-pooler.c-6.us-east-2.aws.neon.tech/neondb` as the *"live production Neon database"*. Neither Neon project ID nor branch ID is documented anywhere in repo configuration.
- **Data Anomalies Not Presumed Intentional:** `accounts`, `crm_opportunity_quotations`, `crm_proforma_invoices`, and `lead_communications` each contain `0` rows while `audit_logs` retains `397` CRM-prefixed audit rows (including `81` Account creates, `27` Communication logs, `93` Contact creates, `142` Lead creates). We **do not** assume empty CRM tables are intentional without explicit confirmation.
- **Required Owner Confirmation Before Wave 1 / Non-Test Work:**
  1. Neon Project ID, Branch Name/ID (`ep-bold-mud-b5210bnt` / `neondb`), and explicit non-production classification from Neon Console.
  2. Confirmation of whether empty CRM tables (`0` accounts/quotes/PIs/communications) are expected dev state vs cleared/stale branch data.
  3. Explicit designation of the separate staging/production host names so `env.py` `KNOWN_PRODUCTION_HOST_PATTERNS` blocks all real non-dev targets definitively.

---

## 3. Target Database Role-Separation Architecture (`revy_migration_owner` & `revy_app_user`)

### 3.1 Security Risk of Current `neondb_owner` Runtime Role
Live `P3-T00-PRE` confirmed `neondb_owner` has:
- `rolsuper = False`, **`rolcreaterole = True`**, **`rolcreatedb = True`**, **`rolbypassrls = True`**, membership in **`neon_superuser`**, DB ownership (`datdba` on `neondb`), ownership of `public` (`pg_database_owner`), and ownership of **all 13 inspected tables**.
- Because a table owner + `neon_superuser` member with `rolbypassrls = True` bypasses PostgreSQL `REVOKE`, `SECURITY DEFINER` `current_user` checks, Row-Level Security, and can execute `ALTER TABLE ... DISABLE TRIGGER`, **`neondb_owner` MUST NOT be used as the normal FastAPI runtime credential once DB trigger authorization security is required**.

### 3.2 Target Two-Role Specification

| Dimension | `revy_migration_owner` (DDL & Trigger Owner Role) | `revy_app_user` (Least-Privilege Runtime Role) |
|---|---|---|
| **Role Attributes** | `LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE NOBYPASSRLS NOREPLICATION` (or Neon project-admin equivalent provisioned strictly for CI/migration jobs; never in runtime app `.env`) | `LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE NOBYPASSRLS NOREPLICATION INHERIT` (must NOT belong to `neon_superuser` or own tables/schemas) |
| **Schema (`public`)** | `USAGE, CREATE` (owns CRM/app schemas or designated target schema) | **`USAGE` ONLY** (`REVOKE CREATE ON SCHEMA public FROM revy_app_user, PUBLIC`) |
| **Object Ownership** | Owns all application tables (`accounts`, `crm_*`, `leads`, `contacts`, `users`, `audit_logs`, `alembic_version`, `breakfast_*`, `roles`, `modules`, etc.) and all `SECURITY DEFINER` / trigger functions | Owns **ZERO** tables, views, triggers, functions, or schemas |
| **Standard Operational Tables** (`accounts`, `contacts`, `leads`, `lead_communications`, `crm_opportunities`, `crm_milestones`, `users`, `roles`, `modules`, `breakfast_*`, `crm_*` catalogue) | Full DDL + DML owner | `SELECT, INSERT, UPDATE, DELETE` as needed by endpoints (`accounts`, `crm_opportunities` protected against `DELETE` by `ON DELETE RESTRICT` when referenced by PIs) |
| **`crm_opportunity_quotations`** | Owner (`ALTER`/`TRIGGER`) | `SELECT, INSERT`; column-restricted `UPDATE` on `Draft`-editable header fields ONLY (**`REVOKE UPDATE (status, is_active, activated_at, activated_by_id, activation_idempotency_key, deactivated_at, deactivated_by_id, deactivation_reason)`**); **`REVOKE DELETE`** |
| **`crm_opportunity_quotation_items`** | Owner | `SELECT, INSERT, UPDATE, DELETE` (enforced by `trg_quotation_item_immutable` checking parent `status = 'Draft'`) |
| **`crm_proforma_invoices`, `crm_proforma_invoice_revisions`, `crm_proforma_invoice_items`** | Owner | **`SELECT` ONLY** (**`REVOKE INSERT, UPDATE, DELETE`** from `revy_app_user`; post-Phase-4 activations/deactivations write via `fn_activate_quotation` / `fn_deactivate_quotation`) |
| **`audit_logs`** | Owner | `SELECT, INSERT` (or `REVOKE INSERT` for lifecycle actions routed via `SECURITY DEFINER`); **`REVOKE UPDATE, DELETE`** + `trg_audit_logs_append_only` |
| **Sequences** | Verified **0** PostgreSQL `CREATE SEQUENCE` / `SERIAL` objects exist in schema (UUID `VARCHAR(36)` PKs + relational `crm_sequences` table); if any future PG sequence is added, grant `USAGE, SELECT` only to `revy_app_user` (`REVOKE ALTER`) | Accesses `crm_sequences` via row-locked `SELECT, INSERT, UPDATE` (never `DELETE`/DDL) |
| **Functions (`fn_activate_quotation`, `fn_deactivate_quotation`)** | Owned by `revy_migration_owner`; `SECURITY DEFINER`; `SET search_path = pg_catalog, <schema>` | `REVOKE ALL FROM PUBLIC`; `GRANT EXECUTE ... TO revy_app_user`; trigger functions remain internal/non-grantable |
| **Responsibilities** | Exclusively executes `alembic upgrade` (`-x sqlalchemy.url=...` / CI job) and creates/alters functions & triggers | Exclusively used by FastAPI `DATABASE_URL` during runtime HTTP serving & background jobs |

---

## 4. FastAPI Startup DDL Dependency & Migration-Managed Design

### 4.1 Verified Startup DDL Occurrences
Note: `backend/main.py` and `backend/app/init_modules.py` do **not** exist; exact verified repository paths are [backend/app/main.py](file:///c:/Users/kavav/OneDrive/Desktop/REVY/Revy_Portal/backend/app/main.py), [backend/app/core/database.py](file:///c:/Users/kavav/OneDrive/Desktop/REVY/Revy_Portal/backend/app/core/database.py), and [backend/app/core/init_modules.py](file:///c:/Users/kavav/OneDrive/Desktop/REVY/Revy_Portal/backend/app/core/init_modules.py):
1. [backend/app/main.py:39](file:///c:/Users/kavav/OneDrive/Desktop/REVY/Revy_Portal/backend/app/main.py#L39) calls `init_db()` on every FastAPI `lifespan` boot -> [database.py:57-60](file:///c:/Users/kavav/OneDrive/Desktop/REVY/Revy_Portal/backend/app/core/database.py#L57-L60) executes `Base.metadata.create_all(bind=engine)`.
2. [backend/app/core/init_modules.py:21](file:///c:/Users/kavav/OneDrive/Desktop/REVY/Revy_Portal/backend/app/core/init_modules.py#L21) calls `Base.metadata.create_all(bind=engine)` inside `ensure_modules_and_memberships()` on every startup.
3. [backend/start.sh:5](file:///c:/Users/kavav/OneDrive/Desktop/REVY/Revy_Portal/backend/start.sh#L5) executes `alembic upgrade head` in the same container runtime environment immediately prior to `uvicorn app.main:app`.

### 4.2 Proposed Migration-Managed Startup Design (Target Refactoring — Deferred Out of Wave 1)
1. **Separate Pre-Start Migration Step:** Run `alembic upgrade head` in a release job/step using `revy_migration_owner` credentials before starting FastAPI containers using `revy_app_user`.
2. **Eliminate Runtime `create_all()` Calls:** Remove `init_db()` (`Base.metadata.create_all`) from `main.py` `lifespan` and from `init_modules.py:21` on PostgreSQL runtime boots (keep SQLAlchemy `create_all` strictly scoped to explicit isolated SQLite test fixtures in `conftest.py` / unit setup).
3. **Fail-Fast Schema Version Check at Startup:** Add a read-only `verify_alembic_schema()` check in `lifespan` that queries `SELECT version_num FROM alembic_version` (plus existence of `alembic_version`) and raises a clear fatal startup error if missing or behind expected application revision — never silently issuing DDL.
4. **Preserve Module & Role Seeding Under `revy_app_user`:** `ensure_roles_and_permissions()` (`init_roles.py`) and `ensure_modules_and_memberships()` (`init_modules.py:23-438`, minus line `21` `create_all`) perform idempotent `SELECT`/`INSERT`/`UPDATE` DML on `permissions`, `roles`, `modules`, `module_roles`, `user_module_memberships`, `users`, and `bms_beverages`, which operate cleanly under `revy_app_user` without `CREATE ON SCHEMA public`.

---

## 5. Migration Recovery Readiness

Verification of [backend/backup_database.py](file:///c:/Users/kavav/OneDrive/Desktop/REVY/Revy_Portal/backend/backup_database.py#L16-L39) and `backend/data_backups/` shows **`backup_database.py` dumps only 22 tables to JSON and omits `audit_logs`, `crm_opportunity_quotations`, `crm_proforma_invoices*`, `crm_sequences`, `modules`, `roles`, and `crm_tax_*` tables**. It is **insufficient** as a production or shared-schema backup!

| Tier | Recovery & Safety Prerequisites Required Prior to Execution |
|---|---|
| **1. Non-Production Ephemeral Isolated Schema Testing (`test_p3_<hex_run_id>`)** | No database-wide PITR required because all objects stay confined to a fresh `test_p3_<hex_run_id>` schema created without `IF NOT EXISTS`, verified by OID + owner before `DROP SCHEMA ... CASCADE`. Must verify fail-closed target guard (`FAIL-CLOSED-01`) and zero `public.` references beforehand. |
| **2. Non-Production Shared `public` Schema Migration** | Confirm Neon branch/project ownership and whether `neondb` empty CRM data is expected; capture Neon branch snapshot / PITR restore timestamp `T0` + full logical dump (`pg_dump --format=custom --schema=public` covering ALL tables including `audit_logs`); test full `upgrade` + `downgrade` first in ephemeral schema `test_p3_<hex_run_id>`; require separate shared-schema execution approval. |
| **3. Production Database Migration (Out of Phase 3 Scope)** | Verified PostgreSQL binary/Neon snapshot + WAL/PITR checkpoint `T0` confirmed restorable; tested dry-run against anonymized production clone; coordinated Wave 2–6 app deployment compatibility verified (`P3-RISK-01`); separate explicit production authorization (`ALLOW_PRODUCTION_MIGRATIONS='true'`) + two-role runtime separation live (`revy_app_user`). Never rely on destructive `alembic downgrade` in production. |

---

## 6. Consolidated Remaining Blockers (`P3-T01` – `P3-T04`)

- **Shared Across Wave 1:** Explicit Wave 1 implementation authorization; fail-closed `env.py`/`database.py` host guard update (`FAIL-CLOSED-01`); Neon project/branch confirmation & snapshot `T0` (before any shared `public` execution).
- **`P3-T01`:** Explicit Wave 1 authorization (+ Neon target confirmation if running beyond ephemeral schemas).
- **`P3-T02`:** Sign-off on [PHASE3_AUDIT_SOURCE_EVIDENCE.md](file:///c:/Users/kavav/OneDrive/Desktop/REVY/Revy_Portal/docs/phase3/PHASE3_AUDIT_SOURCE_EVIDENCE.md) + read-only `EXISTS` counts for `contacts`, `leads`, and `users` (`280` `audit_logs` rows) if exact pre-migration projection is required before execution + `P3-T01` completion.
- **`P3-T03`:** Downstream of `P3-T01` & `P3-T02`.
- **`P3-T04`:** Downstream of `P3-T03`; explicit decision/provisioning for `revy_migration_owner` vs non-owner `revy_app_user` runtime credentials (required before DB trigger security is non-bypassable), plus dynamic `current_schema()` binding in `SECURITY DEFINER` `SET search_path`.
