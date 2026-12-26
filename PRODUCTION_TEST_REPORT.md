# REVY Portal – Production Test Report

**Test Date:** 2026-12-12  
**Target Revision:** `e6f7a8b9c0d1 (head)`  

---

## 1. Test Execution Summary

| Suite | Command | Result | Scope & Notes |
|---|---|---|---|
| **Full Backend Pytest Suite (Post-Final Edits)** | `backend\venv\Scripts\python.exe -m pytest backend\tests -q` | **363 passed, 0 failed, 15 skipped** (129.40s / 0:02:09) | **378 total tests** executed **after** all final migration, merge, and test edits (isolated SQLite `TESTING=1`). Covers all 6 tests in `test_production_migration_readiness.py`, all CRM, BMS, Breakfast, Auth, Users, Roles, Audit, and Reports tests. |
| **Frontend Test Suite** | `node --test frontend/src/__tests__/*.test.*` | **59 passed, 0 failed** | Verified BMS Beverage Management, CRM Collateral/Quotation/PriceList routes, Opportunity Details/Items, Lead qualification, and timezone/navigation contracts. |
| **Frontend Production Build** | `cd frontend && npm run build` | **Passed** (938ms) | 2,035 modules transformed cleanly with Vite 8.3.0. |
| **PostgreSQL Integration Suite (`RUN_PG_INTEGRATION_TESTS=1`)** | `test_pg_phase3_full_security_and_lifecycle.py`, `test_pg_fail_closed_and_isolation.py`, `test_phase3_commercial_and_security.py::test_pg_phase3_triggers_and_security_definer` | **0 executed (15 skipped — Blocked Locally)** | Blocked: `TEST_DATABASE_URL` and `STAGING_DATABASE_URL` are `<missing>`, `C:\Program Files\PostgreSQL\18` has no server binaries, and Docker Desktop Linux Engine is not running. |
| **Staging Backup & Restore Test** | `pg_dump` / `pg_restore` on staging PostgreSQL | **Not Executed (Blocked Locally)** | Blocked by unavailability of staging PostgreSQL server and `pg_dump`/`pg_restore` binaries in this environment. |

---

## 2. Unresolved Issues & Required Pre-Production Tests

1. **Live PostgreSQL Migration & Trigger Verification (`RUN_PG_INTEGRATION_TESTS=1`):**
   - Must be run in an isolated staging/test PostgreSQL database before production deployment to verify `e4f5a6b7c8d9`, `c2d3e4f5a6b7`, `f5a6b7c8d9e0`, and `e6f7a8b9c0d1` triggers, `SECURITY DEFINER` functions, `revy_app_user` role grants, and `verify_alembic_schema()`.
   2. **Pre-existing Frontend Technical Debt (Non-blocking for DB migration):**
      - `CrmOpportunityEditPage.jsx` still contains links to retired `/crm/opportunities/:id/quotations` and `/crm/proforma-invoices/:id` routes, and `PackagesPage.jsx` links to unregistered `/crm/catalogue/packages/:id/edit`.
      