# REVY Portal – Production Readiness Audit

**Audit Date:** 2026-12-12  
**Target Environment:** Supabase PostgreSQL (Session Pooler runtime, Direct owner connection for migrations)  
**Production Baseline Revision:** `a4b5c6d7e8f9`  
**Merged Target Revision:** `e6f7a8b9c0d1`  

---

## 1. Executive Summary & Overall Status

**Overall Status:** **NOT PRODUCTION READY** (until live PostgreSQL migration tests pass with `RUN_PG_INTEGRATION_TESTS=1`)

The codebase fixes resolved the Alembic multi-head split, added `revy_app_user` PostgreSQL grants for the 6 new Branch A tables, fixed SQLite/ORM test parity, and verified all non-CRM and CRM application logic in SQLite. However, **PostgreSQL-specific DDL, triggers, `SECURITY DEFINER` functions, and `revy_app_user` role grants could not be executed locally** because neither a local PostgreSQL binary (`initdb`/`psql`) nor a running Docker daemon is available in this environment.

---

## 2. Root Causes & Findings

| ID | Severity | Component | Root Cause | Fix Implemented |
|---|---|---|---|---|
| **M-01** | **CRITICAL** | Alembic Graph (`a2b3c4d5e6f7`, `b1c2d3e4f5a6`) | Repository had two heads (`d5e6f7a8b9c0` and `f5a6b7c8d9e0`): Branch A forked from `z3a4b5c6d7e8` while Branch B forked from `a4b5c6d7e8f9`. `alembic upgrade head` failed with `Multiple head revisions are present`. | Created merge migration `e6f7a8b9c0d1` (`down_revision = ('d5e6f7a8b9c0', 'f5a6b7c8d9e0')`). |
| **M-02** | **CRITICAL** | PostgreSQL Permissions (`e4f5a6b7c8d9` vs Branch A) | `e4f5a6b7c8d9` granted `revy_app_user` permissions on 71 tables before the 6 new Branch A tables (`crm_price_lists`, `crm_price_list_items`, `crm_quotations`, `crm_quotation_items`, `crm_opportunity_items`, `crm_opportunity_additional_contacts`) existed. | Added least-privilege `revy_app_user` grants + schema `USAGE`-only / `REVOKE CREATE` enforcement for all 6 new tables inside `e6f7a8b9c0d1`, failing loudly if any table is missing on PostgreSQL. |
| **M-03** | **MEDIUM** | `a2b3c4d5e6f7` Downgrade & Partial-Table Checks | `downgrade()` called `op.drop_table(...)` unconditionally without checking table existence; `upgrade()` across `a2b3c4d5e6f7`, `b3c4d5e6f7a8`, `d5e6f7a8b9c0`, and `f5a6b7c8d9e0` skipped pre-existing tables without verifying columns/indexes. | `downgrade()` now checks `inspector.get_table_names()` in child-before-parent order; `upgrade()` now verifies required columns and indexes and raises `RuntimeError` if a pre-existing table is incomplete. |
| **M-04** | **MEDIUM** | `c4d5e6f7a8b9` Quantity Coercion | On SQLite, `quantity` was altered to `Integer` without rounding existing decimal values first; on PG it uses `GREATEST(1, ROUND(quantity))`. Production `crm_opportunity_items` does not exist yet (zero existing data). | Added SQLite `MAX(1, CAST(ROUND(quantity) AS INTEGER))` parity. |
| **M-05** | **LOW** | `c2d3e4f5a6b7` Audit Trigger | `trg_audit_logs_append_only` blocks `UPDATE`/`DELETE` globally on `audit_logs`; historical resolver checks `(application IS NULL OR '' OR 'BREAKFAST')` AND `action IN (75 CRM_* actions)` + `entity_type` match. | Verified Breakfast/BMS audit actions never match `CRM_*` pairs and no module updates/deletes `audit_logs`. |
| **M-06** | **LOW** | `test_crm_phase4_pipeline.py` | `test_opportunity_update_fields` sent `"Wastewater Treatment (WWT)"`, now rejected by `ALLOWED_OPPORTUNITY_BUSINESS_AREAS = {"Biogas", "WWT"}`. | Updated test payload to `"WWT"`. |

---

## 3. Remaining Blockers Before Production Authorization

1. **Execute `RUN_PG_INTEGRATION_TESTS=1` against an isolated PostgreSQL staging/test database** (validating `a4b5c6d7e8f9 -> e6f7a8b9c0d1`, `e4f5a6b7c8d9` triggers, `SECURITY DEFINER` functions, `verify_alembic_schema()`, and `revy_app_user` grants across all 77 ORM tables).
2. **Execute a staging `pg_dump`/`pg_restore` test and confirm Supabase point-in-time / pre-migration snapshot backup** before running `alembic upgrade head`.
3. **Verify live `alembic current` in production equals `a4b5c6d7e8f9`** prior to running the migration.
