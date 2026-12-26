# Phase 3 — Commercial Lifecycle, Concurrency, Frontend & API Verification

## 1. Stage 6 — Real PostgreSQL 18.6 Commercial Lifecycle & Concurrency (`revy_app_user`)

**Verification Classification:** **Verified by real PostgreSQL 18.6** (`test_pg_phase3_full_security_and_lifecycle.py::TestStage6CommercialLifecycleAndConcurrency`) using non-owner `revy_app_user` sessions against Alembic schema `e4f5a6b7c8d9`.

| Business Decision / Scenario | Verified PG Behavior | Result |
| :--- | :--- | :--- |
| **P3-DEC-04 (Parent Account Changes)** | Initial Parent selection copied Billing (`Vadodara`) and Shipping (`Bharuch`) address groups to child Account; updating `parentAccountId` to second Parent (`Mumbai`/`Pune`) changed only the parent relationship and preserved child addresses (`Vadodara`/`Bharuch`). | **Passed** |
| **P3-DEC-01 (Quotation Numbering)** | Created Draft V1 & Draft V2 on same Opportunity concurrently as coexisting Drafts sharing one `quotation_number` with sequential `V1`, `V2`. | **Passed** |
| **P3-DEC-03 (Financial Calculations)** | Draft creation saved `cgstAmount=0.00`, `totalTax=0.00`; activation calculated totals (`7080.00`, GST `1080.00`) via `FinancialCalculator` and `TaxConfiguration` and stored immutable snapshot in PI. | **Passed** |
| **Idempotent Activation Replay** | Replaying `activate_quotation` with identical `idempotencyKey` returned `idempotentReplay=True` and the original `proformaInvoiceId`. | **Passed** |
| **Conflict Guard (Second Active Quote)** | Activating V2 while V1 was active failed with HTTP `409` / `error_code='ACTIVE_QUOTATION_EXISTS'`. | **Passed** |
| **P3-DEC-02 (Deactivate & New PI)** | Deactivating V1 marked V1 `Deactivated` and PI-1 `is_active=false` while preserving PI-1 `status='Issued'`; activating V2 issued separate PI-2 master record (2 historical PIs on Opportunity). | **Passed** |
| **P3-DEC-06 (No Direct PI Mutation)** | `ProformaInvoiceService.update_proforma_invoice` raised `PermissionDeniedError` (`DIRECT_PI_MUTATION_DISABLED`). | **Passed** |
| **Concurrency Race Test (Dual Threads + `Barrier(2)`)** | Two threads executed `activate_quotation` simultaneously on V1 & V2 under `revy_app_user`: exactly **1** succeeded (`OK`) and **1** failed cleanly (`ERR`) via `FOR UPDATE` + `fn_activate_quotation` + partial unique indexes; post-race DB held **1** active quotation and **1** active PI. | **Passed** |

## 2. Stage 7 & Stage 9 — RBAC, API Endpoints & Frontend Regression

- **Backend Commercial & Role Suites (Verified by SQLite / Offline Tests):**
  - `pytest backend/tests/test_phase3_commercial_and_security.py backend/tests/test_centralized_system_roles.py backend/tests/test_pg_fail_closed_and_isolation.py backend/tests/test_pg_phase3_full_security_and_lifecycle.py -v --tb=short`: **`40 passed, 14 skipped`** (the 14 skipped tests are strictly PG-gated integration tests skipped when `RUN_PG_INTEGRATION_TESTS` is unset).
  - Covers HTTP RBAC enforcement (`CRM_SALES_MANAGER`, `CRM_SALES_EXECUTIVE`, `CRM_SALES_COORDINATOR`, read-only `CRM_FINANCE_MANAGER`, `CRM_ADMIN`-only CRM audit access, `ROUTE_RETIRED` HTTP 410/403 on legacy direct PI routes, `ACCOUNT_HIERARCHY_CYCLE` HTTP 422 validation).
- **Frontend Verification (`frontend/`):**
  - `npm run lint` (`oxlint`): **Passed — 0 errors** (`329 warnings` across 122 files in `395ms`).
  - `npm run build` (`vite build` v8.3.0): **Passed — built in `8.33s`** (`2036 modules transformed`, output `dist/assets/index-DWwbBaDS.js` `1,440.42 kB`).
  - *Note:* Live interactive browser clicking via DevTools was not executed in this stage.
