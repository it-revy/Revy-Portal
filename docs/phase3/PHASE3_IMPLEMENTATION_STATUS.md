# REVY Portal Phase 3 — Implementation Status, Verification & Release Guide

**Status:** **Implemented Locally (Workstreams A–H)** | **Shared Neon DB Execution & Role Provisioning: ON HOLD (Awaiting Explicit Authorization)**

---

## 1. Summary of Implemented Workstreams

| Workstream | Scope | Key Implemented Artifacts | Local Verification Status |
|---|---|---|---|
| **A — PG Test Isolation & Fail-Closed Alembic** | Fail-closed target allowlist (`ep-bold-mud-b5210bnt*`, `neondb`), explicit schema requirement, pooler rejection for `test_p3_*` isolated schemas, URL credential redaction, `NullPool`, OID/owner/context cleanup verification | `backend/migrations/env.py`, `backend/tests/pg_isolation_helper.py`, `backend/app/core/database.py` | Verified via offline/mocked unit guards (`test_pg_fail_closed_and_isolation.py`); live PG test intentionally skipped |
| **B — Test Harness & Migration Validation** | Automated target/schema/injection guards, OID/owner cleanup refusal tests, SQLite parity upgrade/downgrade (`a4b5c6d7e8f9 -> e4f5a6b7c8d9 -> a4b5c6d7e8f9`), startup `verify_alembic_schema` multi-head tests | `backend/tests/test_pg_fail_closed_and_isolation.py`, `backend/tests/test_phase3_commercial_and_security.py` | `28 passed, 1 skipped` (`test_pg_fail_closed_and_isolation.py`); `7 passed, 1 skipped` (`test_phase3_commercial_and_security.py`) |
| **C — Migrations 1–4 & Role Separation Design** | 4 linear Alembic revisions (`b1c2d3e4f5a6`, `c2d3e4f5a6b7`, `d3e4f5a6b7c8`, `e4f5a6b7c8d9`), PG triggers (`trg_audit_logs_append_only`, `trg_audit_logs_provenance`, `trg_quotation_insert_guard`, `trg_quotation_immutable`, `trg_quotation_item_immutable`, `trg_quotation_transition_integrity`, `trg_pi_*`), `{q_schema}` `SECURITY DEFINER` lifecycle functions, `revy_migration_owner` / `revy_app_user` script | `backend/migrations/versions/*.py`, `backend/scripts/provision_db_roles.sql` | SQLite `upgrade`/`downgrade` parity & schema head check passed; static zero-`public.` migration scan passed; live PG role/trigger run awaiting PG auth |
| **D — Startup & Migration Separation** | Decoupled DDL from runtime (`init_db()` blocked on PG, `Base.metadata.create_all` removed from `init_modules.py`, read-only `verify_alembic_schema` on PG startup, non-destructive `LEGACY_CEO_RETIRED` handling in `init_roles.py`, `migrate.sh`, updated `start.sh` & `Dockerfile`) | `backend/app/main.py`, `backend/app/core/database.py`, `backend/app/core/init_modules.py`, `backend/app/core/init_roles.py`, `backend/migrate.sh`, `backend/start.sh`, `backend/Dockerfile` | Verified in Python startup tests & pytest |
| **E — Backend Commercial Lifecycle & Financials** | `P3-DEC-01..03`, `P3-DEC-06`: One `QT-xxxxx` per Opportunity, sequential versions (`V1, V2...`), multi-Draft coexistence, services-only lines, zero GST/discount in Draft, atomic Activation via `FinancialCalculator` & strict tax config resolution, GSTIN state validation, foreign currency non-auto-exempt, idempotency, 409 conflict flows, ORM `before_flush` parity guards, disabled direct PI edit/revision (`403`), snapshot-only PI HTML | `backend/app/crm/commercial_service.py`, `backend/app/crm/financial_service.py`, `backend/app/crm/invoice_service.py`, `backend/app/crm/orm_guards.py`, `backend/app/crm/router.py`, `backend/app/crm/invoice_router.py`, `backend/app/crm/permissions.py`, `backend/app/templates/proforma_invoice.html` | Verified via `test_phase3_commercial_and_security.py` on local SQLite |
| **F — Accounts Structured Addresses & Hierarchy** | `P3-DEC-04`, `P3-DEC-05`: Office/Billing/Shipping structured fields, initial parent copy, subsequent parent change preservation (`addressSync=false` default, optional `true`), cycle prevention (`422 ACCOUNT_HIERARCHY_CYCLE`), reconciliation queue & `VERIFIED` transition preserving legacy text | `backend/app/crm/model.py`, `backend/app/crm/schema.py`, `backend/app/crm/service.py`, `backend/app/crm/router.py` | Verified via `test_account_structured_addresses_parent_copy_preserve_sync_and_cycle` |
| **G — CRM Audit Governance** | `P3-DEC-07`: `actor_user_id`, `entity_type`, `version_reference`, `reason`, `application='CRM'`, strict `CRM_ADMIN`-only `/crm/audit-logs` & `/export` (no `IT_ADMIN`/`DIRECTOR` bypass), separated from Breakfast `/audit-logs`, ORM & PG append-only guards | `backend/app/audit/model.py`, `backend/app/audit/repository.py`, `backend/app/audit/service.py`, `backend/app/crm/catalogue_service.py`, `backend/app/crm/permissions.py`, `backend/app/crm/router.py` | Verified via `test_phase3_rbac_matrix_and_strict_audit_permissions` and `test_orm_before_flush_immutability_and_audit_provenance` |
| **H — React 19 Frontend Integration** | Commercial Workspace (`/crm/commercial`), Dedicated Quotation Editor (`/crm/opportunities/:oppId/quotations`, `/crm/quotations/:quotationId`), Read-Only PI Detail (`/crm/proforma-invoices/:id`), CRM Audit Logs (`/crm/audit-logs`, explicit `CRM_ADMIN` only), 2-tab Account Structured Addresses + `addressSync` prompt, Opportunity commercial link migration, Sidebar & App routes | `frontend/src/services/invoiceService.js`, `frontend/src/pages/crm/commercial/*.jsx`, `frontend/src/pages/crm/collateral/InvoiceDetailPage.jsx`, `frontend/src/pages/crm/CrmAuditLogsPage.jsx`, `frontend/src/pages/CrmAccountsPage.jsx`, `frontend/src/pages/CrmOpportunityDetailPage.jsx`, `frontend/src/components/CrmSidebar.jsx`, `frontend/src/App.jsx` | Verified via `vite build` (`0` errors) and `oxlint` (`0` errors) |

---

## 2. Discrepancies Found & Resolved Against Prior Documentation

1. **Scope Reconciliation (`PHASE3_SCOPE.md` vs Master Prompt):** Older planning docs restricted Phase 3 to "Wave 1 DB migrations only". Workstreams A–H from the approved Master Implementation Prompt are now implemented across migrations, backend APIs, security guards, and React 19 UI.
2. **Exception JSON Shape (`AppException`):** Global handler in `backend/app/main.py` serializes `{"success": false, "message": ..., "error_code": ..., "details": ..., **extra_fields}` rather than FastAPI's `{"detail": ...}`. `QuotationFormPage.jsx` and tests handle both shapes cleanly.
3. **Version & UUID Serialization:** Quotation `version` serializes as `"V1"`, `"V2"`, ... (with integer `revisionNumber`), and all Service/TaxConfiguration IDs are `String(36)` UUIDs rather than integers. Frontend state, payload serialization, and display helpers were aligned accordingly.
4. **Role Priority Ordering (`dependencies.py`):** Added CRM commercial roles (`CRM_SALES_MANAGER`, `CRM_SALES_EXECUTIVE`, `CRM_SALES_COORDINATOR`, `CRM_FINANCE_MANAGER`) above base `EMPLOYEE` / `BMS_EMPLOYEE` in `ROLE_PRIORITY` so commercial users holding both `EMPLOYEE` (global) and a CRM module role default to their CRM role when no `X-Role-Used` header is sent.
5. **Global Admin vs Strict `CRM_ADMIN` Check (`P3-DEC-07`):** Frontend `AuthContext.hasRole('CRM_ADMIN')` intentionally returns `true` for `isGlobalAdmin()`; therefore `CrmSidebar.jsx`, `CrmAuditLogsPage.jsx`, and `QuotationFormPage.jsx` check `getModuleRole('CRM') === 'CRM_ADMIN'` / explicit `CRM_ADMIN` membership, matching backend `require_crm_audit_viewer` and `require_crm_admin_only`.
6. **Legacy Role Retirement (`init_roles.py`):** Replaced `db.delete(ceo_role)` with unique non-destructive deactivation (`LEGACY_CEO_RETIRED*`), eliminating `UNIQUE constraint failed` errors on repeated startup and avoiding requiring `DELETE ON roles` for runtime users.
7. **Legacy PI Backfill Fallback (`e4f5a6b7c8d9`):** Updated `issued_at` backfill to `COALESCE(issued_at, created_at, CURRENT_TIMESTAMP)` so legacy `crm_proforma_invoices` rows with null `created_at` still upgrade cleanly to `NOT NULL`.

---

## 3. Verification Summary

- **Frontend Production Build (`npm run build` in `frontend/`):** Exited `0` (`vite v8.3.0`, `2036 modules transformed`, `✓ built in 809ms`).
- **Frontend Linter (`npm run lint` in `frontend/`):** Exited `0` (`oxlint`: `0` errors, `329` pre-existing project warnings across `122` files).
- **Phase 3 & RBAC Backend Suites:** Run command below verified locally on SQLite + offline/mocked PG guards (see latest run output before final sign-off):
  - `backend/tests/test_phase3_commercial_and_security.py` + `test_pg_fail_closed_and_isolation.py` + `test_centralized_system_roles.py`: `40 passed, 2 skipped` (`RUN_PG_INTEGRATION_TESTS=1` tests skipped).
- **Full Backend Suite (`backend/tests`):**
  - Pre-edit baseline: `42 failed, 285 passed, 5 warnings`.
  - Post-implementation (`backend/tests`): `51 failed, 286 passed, 2 skipped, 12 warnings`. Zero failures in `test_phase3_commercial_and_security.py`, `test_pg_fail_closed_and_isolation.py`, `test_centralized_system_roles.py`, or startup/role tests; additional failures vs baseline occur in legacy PI/quotation tests that attempt direct standalone PI creation, editing, or revisions intentionally blocked (`403 DIRECT_PI_MUTATION_DISABLED`) per `P3-DEC-02`, `P3-DEC-03`, and `P3-DEC-06`.
- **Real PostgreSQL Integration Tests:** **NOT EXECUTED** (`RUN_PG_INTEGRATION_TESTS=1` unset; zero DB writes executed against Neon `ep-bold-mud-b5210bnt*`).

---

## 4. Operational Limitations, Prerequisites & Rollback Plan

### Remaining Prerequisites Before Shared Neon / Production Rollout
1. **Explicit Authorization Required** before executing migrations, creating roles (`revy_migration_owner`, `revy_app_user`), or running `RUN_PG_INTEGRATION_TESTS=1` against shared Neon (`ep-bold-mud-b5210bnt.c-7.us-east-2.aws.neon.tech`, direct non-pooler endpoint).
2. **PostgreSQL Role Provisioning:** Customize password placeholders in `backend/scripts/provision_db_roles.sql` and run under owner/admin credentials. Configure `MIGRATION_DATABASE_URL` (`revy_migration_owner` on direct non-pooler host) in release pipeline and `DATABASE_URL` (`revy_app_user`) in application runtime.
3. **Owner-Mode Security Boundary:** As documented in `PHASE3_IMPLEMENTATION_PLAN.md` Section 3.4, DB triggers enforcing `current_user` transition ownership rely on runtime FastAPI connecting as non-owner `revy_app_user`, never `revy_migration_owner` / `neondb_owner`.

### Rollback Procedures
1. **Ephemeral Isolated Test Schema (`test_p3_<12hex>`):**
   - Verified cleanup (`cleanup_isolated_schema` checking schema pattern, OID, owner, DB context) or Alembic downgrade: `alembic -x target_schema=<schema> downgrade a4b5c6d7e8f9`.
2. **Shared/Production Database:**
   - Take PITR snapshot `T` prior to release migration (`backend/migrate.sh`).
   - Application rollback: redeploy prior backend & frontend build matching schema compatibility; **do not run ad-hoc `alembic downgrade` directly on production after live commercial writes without restoring PITR snapshot `T`** because precision/constraint downgrades (e.g. legacy PI nullability & `NUMERIC(18,4) -> Integer` truncation) are destructive.
