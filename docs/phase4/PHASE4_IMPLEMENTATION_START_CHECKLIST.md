# Phase 4 — Implementation Start Checklist & Execution Decision

**Assessment Date:** 2026-12-05  
**Current Alembic Head (Repo & Live Neon):** `f5a6b7c8d9e0` (`0` branches; `71/71` tables)  
**Final Execution Decision:** **`PHASE4_BLOCKED_PENDING_BUSINESS_APPROVAL`**  
*(Co-blocked by open `WP-4.0` technical prerequisites: `backend/.env` role credentials and Chrome DevTools interactive E2E.)*

---

## 1. Completed Items (`Verified`)

1. **Repository & Git Baseline Preserved:** Audited `25` modified files and untracked Phase 3/4 artifacts on `master` without destructive resets or overwrites.
2. **Alembic & Schema Parity on Neon:** Verified live Neon PostgreSQL `18.7` (`ep-bold-mud-b5210bnt-pooler.../neondb`) is already migrated to `f5a6b7c8d9e0` with `71/71` tables owned by `revy_migration_owner`, `verify_alembic_schema()` returning `['f5a6b7c8d9e0']`, `9/9` triggers enabled `'O'`, and `3/3` `SECURITY DEFINER` routines granting `EXECUTE` to `revy_app_user`.
3. **Neon Data Inventory Verified:** Confirmed CRM tables (`accounts`, `leads`, `crm_opportunities`, `crm_opportunity_quotations`, `crm_proforma_invoices`) have `0` rows while existing platform/BMS tables (`users=73`, `audit_logs=1326`, `breakfast_records=17`, etc.) are preserved intact.
4. **Backend Verification Suites Executed (`2026-12-05`):**
   - Targeted Phase 3 offline suite: `40 passed, 14 skipped, 11 warnings in 13.19s`.
   - Full backend suite: `40 failed, 297 passed, 14 skipped, 12 warnings in 107.31s` (`0` Phase 3 regressions; all `40` failures matched `PHASE3_REGRESSION_ANALYSIS.md`).
5. **Frontend Lint & Build Executed (`2026-12-05`):** `oxlint` passed with `0` errors (`318` pre-existing warnings across `122` files); `vite build` succeeded (`2036 modules`, `0` errors in `7.08s`).
6. **Phase 4 Audit & Decision Matrix Delivered:** Reconciled `D-01`–`D-14` against `.gsd/` specs, `docs/phase2/`, `docs/phase3/`, and live code (`D-04`/`D-05`/`D-08` confirmed absent from source; `D-11`, `D-12`, and `D-14` divergences documented).

---

## 2. Pre-Start Checklist (Must Be Checked Off Before Any Phase 4 Coding)

### A. Phase 3 Runtime Closure (`WP-4.0` Technical Prerequisites)
- [ ] **ENV-01 (`BLK-01`):** Configure permanent `revy_app_user` credentials in `backend/.env` `DATABASE_URL` (pooler) and `revy_migration_owner` credentials in `MIGRATION_DATABASE_URL` (direct non-pooler `ep-bold-mud-b5210bnt.c-7.us-east-2.aws.neon.tech/neondb`).
- [ ] **ENV-02 (`BLK-01`):** Boot FastAPI (`uvicorn`) against Neon and verify `SELECT current_user = 'revy_app_user'`, `verify_alembic_schema() == ['f5a6b7c8d9e0']`, and clean startup DML (`ensure_roles_and_permissions`, `ensure_modules_and_memberships`).
- [ ] **ENV-03:** Capture a fresh Neon PITR snapshot / backup prior to any future Phase 4 migration (protecting `73` users, `1,326` audit logs, and BMS records).
- [x] **QA-01 (`BLK-02` — Local Isolated Stack):** Executed interactive browser E2E (`E2E-AUTH-01`, `E2E-COMM-01..04`, `E2E-ACC-01`, `E2E-RBAC-AUDIT-01`) via isolated Chrome `158.0.8127.91` CDP (`7/7` PASSED, `0` errors) on local SQLite stack. *(Neon E2E as `revy_app_user` remains pending `ENV-01`/`ENV-02`.)*

### B. Business Approvals Required (`D-01`–`D-14`)
- [ ] **BIZ-01 (`D-11` — Critical):** Managing Director / Head of Sales ratifies live **7-stage automated funnel** (`Enquiry -> Offer -> Negotiation -> PI Issued -> Supply -> Payment -> Dormant`) vs migrating to `.gsd/SPEC.md` **6-stage funnel** (`Enquiry -> Qualify -> Develop -> Propose/Offer -> Negotiate -> Close`).
- [ ] **BIZ-02 (`D-12` — Critical):** Head of Sales / CRM Admin / MD ratifies Phase 3 `P3-DEC-01..07` (`Draft -> Activated -> Deactivated` + atomic PI) and rules on whether `D-12.2` (Manager pre-approval) and `D-12.5` (sending evidence) are required in Phase 4.
- [ ] **BIZ-03 (`D-14`):** MD / Head of Sales / CFO approve Opportunity reopening roles (`CRM_ADMIN` vs `+ CRM_SALES_MANAGER`), `Won` stage precondition, `PI Issued` reopen fix (`BLK-04`), and closed-period snapshot restatement policy.
- [ ] **BIZ-04 (`D-13`):** CFO / Finance Manager / Head of Sales approve revenue valuation basis (`estimated_value` vs activated PI), FX policy, and periodic snapshot retention.
- [ ] **BIZ-05 (`D-01`, `D-02`):** MD / Head of Sales / Ops Head approve `PO Received` commitment boundary (gating `route_opportunity_requirements()`) and Consultancy activation/assignment rules.
- [ ] **BIZ-06 (`D-03`, `D-06`):** R&D Head / Lab Admin approve `LMS Sample Incoming` two-step physical receipt, 3-tier approval hierarchy, bench worksheets (FS/WWT/BMP/SMA), and bio-disposal tracking *(required only if LIMS is included in Phase 4 scope)*.
- [ ] **BIZ-07 (`D-07`):** Head of Commercial / MD supply canonical `ims_products` SKU Master & MOQ dataset *(required only if IMS is included in Phase 4 scope)*.
- [ ] **BIZ-08 (`D-09`, `D-10`):** CFO / Finance Manager supply written statutory tax invoice series, HSN/SAC rules, and UTR payment allocation rules *(required only if Billing is included in Phase 4 scope)*.
- [ ] **BIZ-09 (`D-04`, `D-05`, `D-08`):** Confirm unassigned legacy IDs are N/A.

### C. QA & Code Hygiene Prerequisites
- [ ] **QA-02 (`BLK-05`):** Approve `P4-OPS-04` disposition to reconcile/retire the `40` pre-existing backend test failures once `D-11` and `D-12` are signed off.
- [ ] **TECH-01:** Remove or quarantine unreachable Phase 5A quotation methods in `backend/app/crm/service.py#L5632-L6191` and stale stage constants in `OpportunityDetailModal.jsx#L32` / `CrmOpportunityEditPage.jsx#L200`.

---

## 3. Recommended Implementation Sequence & First Workstream

1. **Recommended First Workstream — `WP-4.0` (Operational Closure, Runtime `.env` Hardening, Browser E2E & Sales Hub Reconciliation):**
   - Complete `ENV-01`, `ENV-02`, `ENV-03`, `QA-01`, and (once `D-11`/`D-12`/`D-14` are signed off) `BLK-03`/`BLK-04`/`QA-02` so the baseline has `revy_app_user` runtime isolation verified on Neon, green browser E2E, and `0` CI test failures.
2. **First Functional Workstream (After `WP-4.0` & Business Sign-Off):**
   - **Consultancy Activation & `PO Received` Commitment Boundary (`WP-4.3` + `D-01`/`D-02`)** or **Historical Revenue Snapshots (`WP-4.5` + `D-13`/`D-14`)**, because both depend only on internal leadership policy approvals rather than external master datasets (`D-07` SKU Master or `D-09`/`D-10` Finance statutory specs).
   - Keep **LIMS (`WP-4.1`)**, **IMS (`WP-4.2`)**, and **Statutory Billing (`WP-4.4`)** strictly gated behind their respective master datasets and approvals.

---

## 4. Exact Authorization Required to Begin Implementation

To lift the Phase 4 execution lock, the following written authorizations are required:
1. **Database Owner:** Provision/confirm permanent `revy_app_user` (`DATABASE_URL`) and `revy_migration_owner` (`MIGRATION_DATABASE_URL`) credentials in `backend/.env` and verify Neon runtime startup.
2. **QA / Environment Owner:** Enable Chrome DevTools remote debugging (`DevToolsActivePort`) or approve Playwright for Phase 3 browser E2E sign-off.
3. **Managing Director / Head of Sales / CFO:** Written sign-off on [PHASE4_DECISION_APPROVAL_MATRIX.md](file:///c:/Users/kavav/OneDrive/Desktop/REVY/Revy_Portal/docs/phase4/PHASE4_DECISION_APPROVAL_MATRIX.md) (minimum `D-11`, `D-12`, `D-13`, `D-14`, `D-01`) and [PHASE4_SCOPE_APPROVAL.md](file:///c:/Users/kavav/OneDrive/Desktop/REVY/Revy_Portal/docs/phase4/PHASE4_SCOPE_APPROVAL.md) specifying exactly which Work Package (`WP-4.0`, `WP-4.1..4.5`) is authorized to begin.
