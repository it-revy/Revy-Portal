# Phase 4 — Pre-Implementation Audit Report

**Audit Date:** 2026-12-05  
**Target Repository:** `c:\Users\kavav\OneDrive\Desktop\REVY\Revy_Portal`  
**Branch / Baseline:** `master` (ahead of `origin/master` by `1` commit; HEAD `61739dc` + uncommitted Phase 3 closure/schema-drift work)  
**Audit Verdict:** **`PHASE4_BLOCKED_PENDING_BUSINESS_APPROVAL`** *(with open `WP-4.0` technical prerequisites: `backend/.env` role credentials and browser E2E)*

---

## 1. Git Baseline & Working Tree Protection

`git status -s` and `git ls-files --deleted` verified on `2026-12-05`:
- **Deleted tracked files:** `0` (`none`).
- **Modified tracked files (`25`):**
  - Backend config/core/migrations/scripts: `backend/.env.example`, `backend/app/core/config.py`, `backend/app/core/exceptions.py`, `backend/migrations/env.py`, `backend/scripts/provision_db_roles.sql`.
  - Backend audit/CRM: `backend/app/audit/repository.py`, `backend/app/audit/router.py`, `backend/app/audit/service.py`, `backend/app/crm/commercial_service.py`, `backend/app/crm/invoice_model.py`, `backend/app/crm/invoice_service.py`, `backend/app/crm/model.py`, `backend/app/crm/service.py`, `backend/app/templates/proforma_invoice.html`.
  - Backend tests: `backend/tests/pg_isolation_helper.py`, `backend/tests/test_crm_commercial_corrections.py`, `backend/tests/test_crm_proforma_invoice.py`, `backend/tests/test_crm_sales_funnel_automation.py`, `backend/tests/test_pg_fail_closed_and_isolation.py`, `backend/tests/test_phase3_commercial_and_security.py`.
  - Frontend: `frontend/src/components/CrmSidebar.jsx`, `frontend/src/pages/CrmAccountsPage.jsx`, `frontend/src/pages/CrmOpportunityDetailPage.jsx`, `frontend/src/pages/crm/commercial/CommercialWorkspacePage.jsx`, `frontend/src/pages/crm/commercial/QuotationFormPage.jsx`.
- **Untracked files/directories:**
  - `backend/migrations/versions/f5a6b7c8d9e0_add_breakfast_temporary_requests_table.py`
  - `backend/tests/test_pg_phase3_full_security_and_lifecycle.py`
  - `docs/phase3/` (`16` Phase 3 validation/closure markdown files)
  - `docs/phase4/` (pre-existing `9` Phase 4 readiness docs + deliverables prepared in this audit)
- All existing user modifications and untracked files were preserved intact.

---

## 2. Documentation vs. Codebase Reconciliation

Three distinct documentation layers exist in the repository and **do not align** without explicit reconciliation:

1. **`.gsd/` Specs (`.gsd/SPEC.md`, `.gsd/ROADMAP.md`, `.gsd/STATE.md`):**
   - **Outdated / Divergent Snapshot:** `.gsd/STATE.md` (`2026-10-27`) claims `n1o2p3q4r5s6` (`phase5a_opportunity_lifecycle_and_quotations`) descending from `m0n1o2p3q4r5`, references stale Neon host `ep-silent-sound-b49uucbd-pooler...`, and describes a 6-stage Opportunity funnel (`Enquiry -> Qualify -> Develop -> Propose/Offer -> Negotiate -> Close`) plus quotation manager approval before sharing (`Draft -> Internal Review -> Shared with Client -> Accepted -> Superseded -> Rejected`).
   - **Actual Codebase Reality:** Alembic graph has `0` branches and ends at `f5a6b7c8d9e0` (`a4b5c6d7e8f9 -> b1c2d3e4f5a6 -> c2d3e4f5a6b7 -> d3e4f5a6b7c8 -> e4f5a6b7c8d9 -> f5a6b7c8d9e0`). Neither `m0n1o2p3q4r5` nor `n1o2p3q4r5s6` exists in `backend/migrations/versions/`.
2. **`docs/phase3/` (`PHASE3_FINAL_CLOSURE_AND_SIGNOFF.md`, `PHASE3_DEPLOYMENT_READINESS.md`):**
   - **Partially Stale Regarding Neon State:** Previous Phase 3 closure docs recorded shared Neon (`ep-bold-mud-b5210bnt*`) as `BLOCKED_SHARED_NEON` awaiting role provisioning and migration from `a4b5c6d7e8f9 -> f5a6b7c8d9e0`.
   - **Live Neon Reality (`2026-12-05`):** Neon is **already migrated** to `f5a6b7c8d9e0` (`71` tables owned by `revy_migration_owner`, `revy_app_user` least-privilege grants, `9` triggers `'O'`, `3` `SECURITY DEFINER` routines). However, `backend/.env` was **not switched** to `revy_app_user` / `MIGRATION_DATABASE_URL`.
3. **`docs/phase4/` (Initial 9 Files):**
   - Correctly flagged `D-01..D-14` as unapproved and `D-11`/`D-12` as divergent from `.gsd/SPEC.md`, and confirmed `D-04`, `D-05`, `D-08` are absent from source documents.
   - Needed updates to reflect live Neon status (`f5a6b7c8d9e0` already applied; `.env` credential switch still missing) and to verify `schema.py` vs `service.py` inconsistencies discovered during this audit.

---

## 3. Architecture & Codebase Verification Findings

### 3.1 Backend Architecture (`backend/app/`)
- **Core & Auth (`core/config.py`, `core/database.py`, `core/dependencies.py`, `core/init_roles.py`, `core/init_modules.py`):**
  - `init_db()` fails closed on PostgreSQL (`RuntimeError: DDL PROHIBITED AT RUNTIME`).
  - `verify_alembic_schema()` enforces exact read-only match against `ScriptDirectory.get_heads()` (`['f5a6b7c8d9e0']`).
  - `ROLE_PRIORITY` in `dependencies.py` prioritizes `CRM_*` roles ahead of `EMPLOYEE` / `BMS_EMPLOYEE`.
  - `ensure_roles_and_permissions()` and `ensure_modules_and_memberships()` run idempotent DML at startup (requiring `INSERT`/`UPDATE`/`DELETE` on role/module tables — granted to `revy_app_user` in `provision_db_roles.sql`).
- **CRM & Commercial Lifecycle (`crm/model.py`, `crm/commercial_service.py`, `crm/financial_service.py`, `crm/invoice_service.py`, `crm/orm_guards.py`, `crm/router.py`, `crm/invoice_router.py`):**
  - **Opportunity Pipeline (`model.py#L168-L171`, `schema.py#L1705`):** Enforces 7-stage `CHECK` constraint `ck_crm_opportunities_stage` (`Enquiry`, `Offer`, `Negotiation`, `PI Issued`, `Supply`, `Payment`, `Dormant`).
  - **Stage Automation (`service.py#L4497-L4502`):** Rejects manual stage hopping; stages advance via business events (`LEAD_QUALIFIED` -> `Enquiry`, `FIRST_QUOTATION_CREATED` -> `Offer`, `COMMERCIAL_QUOTATION_REVISED` -> `Negotiation`, `activate_quotation` -> `PI Issued`, `confirm-order` -> `Supply`, `track-payment` -> `Payment`, `mark-dormant` -> `Dormant`).
  - **Quotation Lifecycle (`model.py#L770-L868`, `commercial_service.py`, `router.py#L1095-L1254`):** Enforces `Draft -> Activated -> Deactivated` (`ck_opp_quote_status_valid`, `ck_opp_quote_active_consistency`, partial unique `uq_crm_opp_one_active_quotation`, `uq_opp_quote_activation_idem`). Legacy endpoints `/submit`, `/approve`, `/share`, `/revise`, `/save-current` return HTTP `403 ROUTE_RETIRED`.
  - **Dead / Unreachable Legacy Quotation Methods (`service.py#L5632-L6191`):** `CrmService` still contains unused Phase 5A quotation methods (`create_opportunity_quotation`, `submit_quotation_for_review`, `approve_quotation`, `mark_quotation_shared`, `revise_opportunity_quotation`) referencing `"R1"` and `"Under Review"`/`"Approved"`/`"Shared"`/`"Superseded"` statuses that violate `ck_opp_quote_status_valid` if ever called.
  - **Proforma Invoice Isolation (`invoice_model.py`, `invoice_router.py`, `orm_guards.py`):** Direct PI mutations return `403 DIRECT_PI_MUTATION_DISABLED`. Three PostgreSQL triggers (`trg_pi_master_immutable`, `trg_pi_revision_immutable`, `trg_pi_item_immutable`) and `orm_guards.py` enforce PI immutability.
  - **Reopen Discrepancy (`schema.py#L1772` vs `service.py#L5481, L5517`):** `OpportunityReopenRequest` allows `PI Issued` in `reopenStage`, but `CrmService.reopen_opportunity` rejects `PI Issued` (`open_stages` omits it) and restricts reopening to `CRM_ADMIN` / Global Admin (`CRM_SALES_MANAGER` excluded).
  - **Downstream Placeholder Tables (`model.py#L533-L768`):** `crm_consulting_engagements`, `crm_sample_submissions`, `crm_sample_tests`, `crm_testing_charges`, `crm_product_transactions`, `crm_milestones` exist with basic `route_opportunity_requirements()` (`service.py#L5109`) that directly inserts `SampleSubmission(status="Received")` and `ProductTransaction(status="Pending")` on demand — **not** gated on `PO Received` (`D-01`) or `LMS Sample Incoming` (`D-03`).
- **Audit Separation (`audit/router.py#L26`, `crm/router.py#L1729-L1823`, `crm/permissions.py#L25-L41`):**
  - `/api/v1/audit-logs` passes `exclude_application="CRM"`.
  - `/api/v1/crm/audit-logs` and `/export` enforce `require_crm_audit_viewer` (explicit `CRM_ADMIN` only, no Global Admin `*` bypass).

### 3.2 Frontend Architecture (`frontend/src/`)
- Routes in `App.jsx` and navigation in `CrmSidebar.jsx` align with Phase 3 (`/crm/commercial`, `/crm/opportunities/:oppId/quotations`, `/crm/quotations/:quotationId`, `/crm/proforma-invoices/:id`, `/crm/audit-logs`).
- **Minor Legacy UI Drift:** `frontend/src/modules/crm/components/OpportunityDetailModal.jsx#L32` still declares `const STAGES = ['Enquiry', 'Qualify', 'Develop', 'Propose/Offer', 'Negotiate', ...]`, and `frontend/src/pages/CrmOpportunityEditPage.jsx#L200,L270,L538` maps `'Propose'` -> `'Propose/Offer'`, whereas `CrmOpportunitiesPage.jsx#L29` uses the live 7-stage list.

---

## 4. Database & Test Execution Evidence (`2026-12-05`)

| Check | Target / Command | Result |
|---|---|---|
| **Alembic Graph** | `alembic heads` | `f5a6b7c8d9e0 (head)`, `0` branches (`a4b5c6d7e8f9 -> f5a6b7c8d9e0`) |
| **Neon Read-Only Inspection** | `ep-bold-mud-b5210bnt-pooler.../neondb` (PG 18.7) | `alembic_version=['f5a6b7c8d9e0']`; `71` tables owned by `revy_migration_owner`; `revy_app_user` + `revy_migration_owner` exist; `9` triggers `'O'`; `3` `SECURITY DEFINER` routines; `0` CRM rows; active BMS/platform rows (`users=73`, `audit_logs=1326`, `breakfast_records=17`, etc.) |
| **Neon `.env` Credentials** | `backend/.env` inspection (redacted) | **FAIL:** `DATABASE_URL` uses `neondb_owner` (not `revy_app_user`); `MIGRATION_DATABASE_URL` is `NOT_SET` |
| **Targeted Phase 3 Pytest** | `pytest test_phase3_commercial_and_security.py test_centralized_system_roles.py test_pg_fail_closed_and_isolation.py test_pg_phase3_full_security_and_lifecycle.py -q` | `40 passed, 14 skipped, 11 warnings in 13.19s` (`RUN_PG_INTEGRATION_TESTS` unset) |
| **Full Backend Pytest** | `pytest backend/tests -q --tb=no` | `40 failed, 297 passed, 14 skipped, 12 warnings in 107.31s` |
| **Frontend Lint & Build** | `cd frontend; npm run lint; npm run build` | `oxlint`: `318 warnings, 0 errors` (`315ms`, `122` files); `vite build`: `2036 modules`, `0 errors` (`7.08s`) |
| **Chrome DevTools E2E** | `browser` subagent (`mcp_chrome_devtools_list_pages`) | **FAILED (`Not verified`):** `DevToolsActivePort` missing (`ENOENT`); Playwright not installed |
