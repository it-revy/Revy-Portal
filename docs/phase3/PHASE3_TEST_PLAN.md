# PHASE 3: POSTGRESQL MIGRATION, TRIGGER & COMPATIBILITY TEST PLAN

**Document ID:** `PHASE3_TEST_PLAN.md`  
**Phase:** Phase 3 — Database Migrations Only (`P3-DEC-01`, `P3-DEC-02`, `P3-DEC-03` Option A APPROVED; Deployment Safety APPROVED)  
**Current Execution Status:** **Plan Only — Zero tests executed, zero DB connections opened, Wave 1 ON HOLD.**

---

## 1. PostgreSQL Testing Architecture & Schema Ownership (`P3-DEC-02` Option A)

### 1.1 Verified Baseline Harness Limitations
- `conftest.py:6` forces `TESTING=1`, routing `database.py:13-19` to local SQLite (`test_isolated_suite.db`) when `TEST_DATABASE_URL` is unset.
- `database.py:18` unconditionally passes `connect_args={"check_same_thread": False}` (fails under `psycopg2`).
- `conftest.py:17-235` executes SQLite-only `PRAGMA`/`sqlite_master` introspection and global seed commits without PostgreSQL schema isolation.

### 1.2 Dialect-Safe PostgreSQL Test Engine, Schema Isolation & Strict Ownership Cleanup
When Wave 1 is authorized, PostgreSQL migration and trigger tests execute through a dedicated PG fixture (never reusing `conftest.py`'s SQLite `setup_test_database`):

1. **Strict Unique Schema Generation:**
   - Generate `run_id = uuid.uuid4().hex[:12]` uniquely per test run and set `schema_name = f"test_p3_{run_id}"`.
   - Validate `re.fullmatch(r"^test_p3_[0-9a-f]{12}$", schema_name)` and `schema_name not in ("public", "pg_catalog", "information_schema")` and `not schema_name.startswith("pg_")`.
2. **Exclusive Schema Creation (Without `IF NOT EXISTS`) & Identity Capture:**
   - Execute `CREATE SCHEMA "{schema_name}"` **strictly WITHOUT `IF NOT EXISTS`** (failing cleanly if any collision exists).
   - Immediately after creation inside the same setup step, query PostgreSQL catalog and store immutable identity fields in `ActiveRunContext`:
     ```sql
     SELECT oid, pg_get_userbyid(nspowner) AS owner_name
     FROM pg_namespace
     WHERE nspname = :schema_name;
     ```
   - Record `(schema_name, created_oid, created_owner)` on `ActiveRunContext`; abort immediately if missing or if `created_owner != expected_role`.
3. **Search Path & Alembic Version Table Isolation:**
   - Attach SQLAlchemy `connect` listener running `SET search_path TO "{schema_name}"` on every connection (omitting `public` from mutable search path).
   - Configure Alembic `context.configure(..., version_table_schema=schema_name, include_schemas=False)` so `alembic_version` lives exclusively in `"{schema_name}".alembic_version`.
4. **SQLAlchemy Connection Isolation & DDL Rules:**
   - Build engine via `create_engine(pg_url, poolclass=NullPool, connect_args={})` (no `check_same_thread`); dispose via `engine.dispose()` prior to cleanup.
   - Migrations 1–4 MUST use **unqualified** object names and are statically verified to contain zero hardcoded `public.` prefixes.
   - Shared built-ins (`pg_catalog` functions like `NOW()`, `hashtext()`, PL/pgSQL) resolve cleanly without mutating shared database-level objects; all CRM/Audit/Users baseline tables exist locally in `"{schema_name}"`.
5. **Fail-Closed Cleanup Verification (Abort If Any Check Fails):**
   - Executed in `finally:` strictly after `engine.dispose()`:
     1. Verify `schema_name == active_run_context.schema_name`.
     2. Verify `re.fullmatch(r"^test_p3_[0-9a-f]{12}$", schema_name)`.
     3. Verify `schema_name not in ("public", "pg_catalog", "information_schema")` and `not schema_name.startswith("pg_")`.
     4. Re-query `SELECT oid, pg_get_userbyid(nspowner) FROM pg_namespace WHERE nspname = :schema_name` and verify `oid == active_run_context.created_oid` AND `owner_name == active_run_context.created_owner`.
     5. **Abort cleanup (`raise RuntimeError(...)`) without running `DROP SCHEMA` if ANY identity check fails** — guaranteeing no schema other than the exact schema OID created by the current run can ever be dropped.
     6. Only when all checks pass, execute `DROP SCHEMA "{schema_name}" CASCADE`.

---

## 2. Fail-Closed Database Target Verification Rules (Alembic & Pytest)

Both **Alembic (`env.py`)** and **pytest (PG test engine factory)** MUST independently validate resolved target URLs before opening any DB connection:
1. Allowlist ONLY `ep-bold-mud-b5210bnt-pooler.c-7.us-east-2.aws.neon.tech` and `ep-bold-mud-b5210bnt.c-7.us-east-2.aws.neon.tech` (`db = neondb`), replacing stale `ep-silent-sound-b49uucbd*`.
2. Reject all unknown hosts by default.
3. Reject all known production host patterns (`ep-production`, `prod-db`, `revy-production`).
4. Never rely exclusively on `ENVIRONMENT` being unset or `'development'` (require non-prod `ENVIRONMENT` NOT in `('production', 'staging')`, exact host+DB allowlist match, AND explicit PG migration/test gate).
5. Verify resolved target pre-execution; abort on missing/malformed/ambiguous URLs; strictly redact logs to `{scheme}://{hostname}/{dbname}` (zero passwords/usernames/tokens).

---

## 3. Authorized Phase 3 Test Matrix (All Status: Planned / Not Executed)

| Test Group | Target / Feature | DB Connection? | Exact Scenarios & Assertions |
|---|---|---|---|
| **FAIL-CLOSED-01** | Dual Target Guard (`env.py` + pytest helper) | **No (0 DB connections)** | Independent offline validation across **10 required cases** with sentinel secrets (`FAKE_USER_SENTINEL`, `FAKE_PASS_XYZ_987`, `SECRET_KEY=TOK`): `ENVIRONMENT=production`; `ENVIRONMENT=staging`; missing config / unset `ENVIRONMENT` without opt-in; unknown host; wrong DB name; wrong scheme; malformed `DATABASE_URL`; missing hostname; production hostname; and strict credential redaction in all logs/errors |
| **ISOL-01** | Ephemeral Schema Ownership & Cleanup | Yes (PG post-auth) | Verify `CREATE SCHEMA` without `IF NOT EXISTS` fails on duplicate; verify OID + owner capture matches `pg_namespace`; verify `alembic_version` lives in `test_p3_*`; negative cleanup tests prove tampered OID, wrong owner, wrong active run context, `public`, `pg_catalog`, or `information_schema` aborts cleanup cleanly before `DROP SCHEMA`; verify `public.` absent from migration DDL |
| **MIG-01 (`P3-T01`)** | `b1c2d3e4f5a6` (`accounts`) | Yes (isolated schema) | Existing Accounts default to `'NOT_REVIEWED'` (`PARTIALLY_RECONCILED` only when non-ambiguous fields coexist with unparsed text) and **never** become `'VERIFIED'`; legacy address columns preserved 100%; self-parent rejected (`ck_accounts_no_self_parent`); `'VERIFIED'` settable only via explicit authorized verification |
| **MIG-02 (`SEC-02B`, `SEC-03`)** | `c2d3e4f5a6b7` (`audit_logs` + trigger) | **Blocked pending 75-pair Evidence Artifact** | Seeds 5 cases pre-upgrade: (1) valid `(action, entity_type)` on `'BREAKFAST'`/`NULL`/whitespace → `'CRM'`; (2) valid action + unrelated/missing `entity_type` → stays `'BREAKFAST'`; (3) unlisted `CRM_*` action + CRM entity → stays `'BREAKFAST'`; (4) non-CRM action + CRM entity → stays `'BREAKFAST'`; (5) `'PLATFORM'`, `'AUTH'`, `'LMS'`, `'IMS'`, `'FINANCE'`, `'HR'`, `'OTHER_APP'` preserved; post-upgrade `UPDATE`/`DELETE audit_logs` raises `42501` (`trg_audit_logs_append_only`) |
| **MIG-03 (`P3-T03`)** | `d3e4f5a6b7c8` (quotations) | Yes (isolated schema) | `quantity` accepts `NUMERIC(18,4)`; `uq_crm_opp_one_active_quotation`, `uq_opp_quote_activation_idem`, `uq_crm_opp_quotations_opp_rev` enforced |
| **MIG-04 (`SEC-04`, `P3-T04`)** | `e4f5a6b7c8d9` (`crm_proforma_invoices` + FKs) | Yes (isolated schema) | Standalone `quotation_id = NULL` & multi-PI legacy preserved (`'LEGACY'`); max-1 `is_active = true` per Opp; new SQL `INSERT` defaults `is_active = false`; `'ACTIVATION'` PI enforces `quotation_id IS NOT NULL` & 1:1; **`ON DELETE RESTRICT`** blocks deleting referenced `Account`, `Opportunity`, or `OpportunityQuotation` |
| **DB-IMM-PI (`SEC-05A`)** | `e4f5a6b7c8d9` PI triggers | Yes (isolated schema) | `trg_pi_master_immutable` blocks `DELETE` & financial/FK `UPDATE` (`42501`) while permitting controlled `is_active: true -> false` deactivation; `trg_pi_revision_immutable` & `trg_pi_item_immutable` block all `UPDATE`/`DELETE` (`42501`) |
| **DB-IMM-Q (`P3-T04`)** | Controlled Trigger Auth, Role Privileges & State-Aware Quotation/Item Triggers | Yes (isolated schema; test under restricted `revy_app_user` role + owner residual verification) | **Positive:** (1) `Draft` header/commercial edits succeed under `revy_app_user`; (2) `Draft` item `INSERT`/`UPDATE`/`DELETE` succeed; (3) authorized `SECURITY DEFINER` `fn_activate_quotation` (`Draft -> Activated` + atomic PI + revision + items + `CRM_QUOTATION_ACTIVATED` audit under `revy_migration_owner` with locked `SET search_path = pg_catalog, <schema>`) commits cleanly when invoked via `GRANT EXECUTE` to `revy_app_user`; (4) authorized `SECURITY DEFINER` `fn_deactivate_quotation` (`Activated -> Deactivated` updating only deactivation metadata + linked PI deactivation + audit) commits cleanly; (5) new independent version `Draft` `INSERT` succeeds.<br>**Negative (all fail cleanly — no session GUC bypass):** (6) `revy_app_user` direct SQL `UPDATE crm_opportunity_quotations SET status = 'Activated' ...` fails on `REVOKE UPDATE` + `trg_quotation_immutable` (`42501`); (7) **`revy_app_user` spoof attempt** — direct SQL `UPDATE` on `crm_opportunity_quotations` **combined with manual `INSERT` of fake `crm_proforma_invoices` + `crm_proforma_invoice_revisions` + `audit_logs` rows** — fails (`42501` / privilege denied), proving security does NOT rely on deferred row-existence checks alone; (8) custom session GUC (`SET LOCAL myapp.*`) set by `revy_app_user` still fails `42501`; (9) `revy_app_user` direct `INSERT`/`UPDATE`/`DELETE` on `crm_proforma_invoices`/`_revisions`/`_items` fails; (10) `PUBLIC` (unprivileged role without explicit `EXECUTE` grant) calling `fn_activate_quotation`/`fn_deactivate_quotation` fails `42501`; (11) `search_path` shadowing attempt on temporary/user-schema shadow tables inside `SECURITY DEFINER` fails/is immune; (12) editing `Activated` or `Deactivated` commercial/snapshot columns or editing commercial columns during `Activated -> Deactivated` fails `42501`; (13) `Activated -> Draft`, non-`Draft` `DELETE`, and `INSERT`/`UPDATE`/`DELETE` on items of `Activated`/`Deactivated` quotes fail `42501`; (14) unauthorized API caller (`CRM_FINANCE_MANAGER`) rejected `403` before DB write.<br>**Single-Role / Owner Limit Check:** Verify and log explicitly that if connected directly as `revy_migration_owner` / `neondb_owner` / superuser instead of `revy_app_user`, table-owner bypass allows direct `INSERT`/`UPDATE`/`DISABLE TRIGGER` (must fail audit readiness check for production unless separate `revy_app_user` runtime role is active) |
| **COMPAT-01 (`P3-T05-GATE`)** | Upgrade, Ephemeral Rollback & App Compatibility | Yes (isolated schema) | Full `a4b5c6d7e8f9` → `e4f5a6b7c8d9` upgrade, ephemeral `downgrade a4b5c6d7e8f9`, OID/owner-verified cleanup, compatibility matrix, & credential-free log capture |
