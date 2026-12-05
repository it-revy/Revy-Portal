# Phase 4 — Authoritative Work Package Implementation Plan

**Plan Date:** 2026-12-05  
**Source of Truth Work Package IDs:** `WP-4.0`, `WP-4.1`, `WP-4.2`, `WP-4.3`, `WP-4.4`, `WP-4.5`  
**Execution Lock:** Only `WP-4.0` non-conflicting technical readiness tasks are underway; `WP-4.1`–`WP-4.5` remain **locked** until their gating business decisions and external datasets are approved.

---

## WP-4.0 — Technical Foundation & Phase 3 Closure *(Priority 1 — Active / Partially Blocked)*

- **Objective:** Close remaining Phase 3 runtime/QA gaps (`revy_app_user` + `MIGRATION_DATABASE_URL` in `backend/.env`, Neon runtime boot verification, Neon PITR snapshot documentation, interactive browser E2E, and post-decision legacy code/test hygiene).
- **Business Requirements:** Preserve Phase 3 (`P3-DEC-01..07`, `f5a6b7c8d9e0`); execute `D-11`/`D-12`/`D-14` cleanup only after leadership ratification.
- **Backend Changes:** Switch `backend/.env` credentials (owner action); post-ratification: reconcile `schema.py#L1772` vs `service.py#L5517` (`PI Issued` reopen), `service.py#L5481` reopen RBAC, quarantine/remove dead `service.py#L5632-L6191` methods, and fail closed on dev `JWT_SECRET` in `config.py#L31` under prod/staging.
- **Frontend Changes:** Post-`D-11` ratification: clean stale 6-stage labels in `OpportunityDetailModal.jsx#L32` and `CrmOpportunityEditPage.jsx#L200`.
- **Database Changes:** None (`0` migrations; Neon already at `f5a6b7c8d9e0` with `71/71` tables). Capture Neon PITR snapshot `T0` before any future DDL.
- **API Changes:** None until `D-11`/`D-12`/`D-14` ratified.
- **Security Requirements:** Eliminate `neondb_owner` from runtime `DATABASE_URL`; enforce `revy_app_user` runtime + `revy_migration_owner` direct non-pooler `MIGRATION_DATABASE_URL`.
- **Dependencies:** Database Owner (`backend/.env` permanent credentials + Neon PITR); QA/Environment (`DevToolsActivePort` / isolated headless Chrome CDP); MD/Head of Sales (`D-11`, `D-12`, `D-14` for `P4-OPS-04`).
- **Acceptance Criteria:** `SELECT current_user = 'revy_app_user'` on live Neon FastAPI boot; `GET /api/v1/health` = `200`; `verify_alembic_schema()` = `['f5a6b7c8d9e0']`; interactive browser E2E passing; `0` unresolved regressions.
- **Tests:** Targeted Phase 3 suite (`40 passed, 14 skipped`), Full suite (`P4-OPS-04` triage post-`D-11`/`D-12`), real PG 18 integration suite, isolated headless Chrome E2E (`E2E-AUTH-01`, `E2E-COMM-01..04`, `E2E-ACC-01`, `E2E-RBAC-AUDIT-01`).
- **Documentation & Deployment:** Update `PHASE3_FINAL_CLOSURE_AND_SIGNOFF.md`, `PHASE4_DATABASE_MIGRATION_REPORT.md`, `PHASE4_TEST_EXECUTION_REPORT.md`, `PHASE4_DEPLOYMENT_READINESS.md`.

---

## WP-4.1 — Phase 5B: Laboratory & LIMS Commercial Handoff *(Gated on `D-01`, `D-03`, `D-06`)*

- **Objective:** Deliver controlled `PO Received` -> Lab Order requisition -> `LMS Sample Incoming` -> physical receipt (`SMP-xxxxx`) -> FS/WWT/BMP/SMA bench worksheets -> 3-tier approval (`Analyst -> Supervisor -> R&D Head -> Lab Admin Dispatch`) -> bio-disposal tracking.
- **Business Requirements:** `D-01`, `D-03`, `D-06` approved; written bench worksheet schemas supplied.
- **Backend Changes:** Enable `LMS` module & roles in `init_modules.py`; normalize/replace placeholder `SampleSubmission` workflow; gate `route_opportunity_requirements()`; add `LMS` service/router/permissions & `audit_logs.application='LMS'`.
- **Frontend Changes:** LMS Sample Incoming queue, Physical Receipt modal, Bench Worksheets UI, 3-Tier Approval & Dispatch screens, Sidebar/App routes.
- **Database Changes:** Alembic migration off `f5a6b7c8d9e0` (`revy_migration_owner`) adding LIMS lab order, worksheet, 3-tier sign-off, and disposal tables + `revy_app_user` least-privilege grants & append-only approval triggers.
- **API Changes:** `/api/v1/lms/incoming`, `/samples/{id}/confirm-receipt`, `/worksheets`, `/approve`, `/dispatch`, `/dispose`.
- **Security Requirements:** Strict `LMS` RBAC isolation (CRM cannot confirm physical sample receipt; 3-tier segregation of duty).
- **Dependencies:** `WP-4.0` complete; `D-01`, `D-03`, `D-06` signed off; worksheet templates supplied.
- **Acceptance Criteria & Tests:** Upgrade/downgrade PG tests, `Barrier` barcode sequence concurrency tests, 3-tier RBAC negative tests, `LMS` browser E2E, clean lint & build.
- **Documentation & Deployment:** Update LIMS API/ER docs + Neon PITR snapshot prior to migration.

---

## WP-4.2 — Phase 5C: Product Orders & Inventory Management (IMS) *(Gated on `D-01`, `D-07`)*

- **Objective:** Implement canonical `ims_products` SKU Master, MOQ validation, `crm_product_orders` customer PO verification, repeat orders, concurrency-safe stock movement ledger, and dispatch challan logging.
- **Business Requirements:** `D-01`, `D-07` approved; leadership-supplied canonical SKU Master & MOQ dataset.
- **Backend / Frontend / DB / API:** Enable `IMS` module & roles; Alembic migration for `ims_products`, `crm_product_orders`, `ims_stock_movements` (append-only trigger + `revy_app_user` grants); MOQ & stock reservation `SELECT ... FOR UPDATE`; IMS SKU Master, PO Verification, Stock Ledger & Dispatch UI.
- **Security & Dependencies:** Strict `IMS` RBAC + `audit_logs.application='IMS'`; blocked on `WP-4.0`, `D-01`, `D-07`, and SKU Master dataset.
- **Tests:** MOQ rejection tests, `Barrier` concurrent stock deduction tests, PG ACL/trigger tests, IMS browser E2E.

---

## WP-4.3 — Consultancy Engagement Activation & Milestones *(Gated on `D-01`, `D-02`)*

- **Objective:** Enforce segregation of duty between commercial Sales Draft creation and Director / Operations Head activation, lead-consultant assignment, and milestone sign-offs on `crm_consulting_engagements` & `crm_milestones`.
- **Business Requirements:** `D-01` (`PO Received` gate), `D-02` approved.
- **Backend / Frontend / DB / API:** Gate `route_opportunity_requirements()` on verified `PO Received`; add activation/assignment endpoints & UI; Alembic migration if extra assignment/sign-off columns required + `revy_app_user` grants.
- **Tests:** RBAC segregation tests, milestone state transition tests, browser E2E.

---

## WP-4.4 — Phase 5D: Statutory Billing, GST Tax Invoicing & Payments *(Gated on `D-09`, `D-10`)*

- **Objective:** Implement statutory tax invoices (`billing_invoices`, `billing_invoice_items`), consecutive statutory series, HSN/SAC GST rules, payment receipts (`billing_payments`, `billing_payment_allocations`), and UTR reconciliation strictly isolated from immutable CRM Proforma Invoices (`crm_proforma_invoices`).
- **Business Requirements:** Written Finance policy for `D-09` and `D-10`.
- **Backend / Frontend / DB / API:** Dedicated billing module (`audit_logs.application='BILLING'`); `Decimal`-exact calculations; immutable triggers on issued tax invoices and payment allocations; zero mutation of `crm_proforma_invoices` (`trg_pi_*`).
- **Tests:** `Barrier` consecutive statutory invoice numbering tests, over-allocation prevention tests, `trg_pi_*` preservation regression tests, browser E2E.

---

## WP-4.5 — Historical Reporting Snapshots & Cross-Module Hardening *(Gated on `D-11`..`D-14`)*

- **Objective:** Implement approved historical revenue snapshot engine, FX reporting rules (`D-13`), Opportunity reopening restatement/adjustment rules (`D-14`), and final cross-module PG/security/E2E release hardening.
- **Business Requirements:** `D-11`, `D-12`, `D-13`, `D-14` approved.
- **Backend / Frontend / DB / API:** Snapshot table(s) with append-only/period-lock controls; currency-grouped snapshot & restatement queries; executive reporting UI; full regression + PG + backup/restore + browser E2E release gate.
