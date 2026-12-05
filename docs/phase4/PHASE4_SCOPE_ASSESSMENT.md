# Phase 4 — Scope Assessment & Discovery Report

> [!IMPORTANT]
> **Governance Classification: `DISCOVERY / UNAPPROVED — NO IMPLEMENTATION AUTHORIZED`**
> There is no approved standalone `docs/phase4/` requirements specification in the repository. All downstream functional work remains **unapproved** and gated on business decisions `D-01` through `D-14` documented in [.gsd/SPEC.md](file:///c:/Users/kavav/OneDrive/Desktop/REVY/Revy_Portal/.gsd/SPEC.md), [.gsd/ROADMAP.md](file:///c:/Users/kavav/OneDrive/Desktop/REVY/Revy_Portal/.gsd/ROADMAP.md), and pre-Phase-3 governance history.

---

## 1. Post-Phase-3 Baseline Reconciliation

- **ORM / Alembic Schema Drift Resolved:** `breakfast_temporary_requests` (`backend/app/breakfast/model.py#L247`) is an active application table (`breakfast/router.py`, `breakfast/service.py`, `calendar_service.py`, `reports/service.py`, `EmployeeDailyPage.jsx`) and has been migrated via Alembic revision **`f5a6b7c8d9e0`** (`71/71` live tables in PostgreSQL 18.6 matching SQLAlchemy ORM `Base.metadata`).
- **Remaining Pre-Cutover / QA Items (Outside Code Completion):**
  1. **Shared Neon Runtime `.env` Credentials (`P4-OPS-01`):** **`Blocked`** — Shared Neon (`ep-bold-mud-b5210bnt*`, PG `18.7`) is already migrated to `f5a6b7c8d9e0` with `revy_migration_owner`/`revy_app_user` roles provisioned, **but** `backend/.env` still uses `neondb_owner` and omits `MIGRATION_DATABASE_URL`.
  2. **Chrome DevTools Interactive Browser E2E (`P4-OPS-03`):** `NOT_VERIFIED` — Chrome remote debugging was unavailable (`DevToolsActivePort ENOENT`).
  3. **Legacy Test Suite Alignment (`P4-OPS-04`):** `40` non-Phase-3/legacy tests (proven against pre-Phase-3 codebase/persistent SQLite/Neon-DNS/retired Phase 5A routes) remain documented for product-owner disposition.

---

## 2. Candidate Phase 4 Scope Classification

### Group A — Operational Cutover & QA Completion Candidates *(Pending Owner / Env Authorization)*

| Candidate ID | Item | Source | Gate / Status |
| :--- | :--- | :--- | :--- |
| **P4-OPS-01** | Configure permanent `revy_app_user` (`DATABASE_URL`) and `revy_migration_owner` (`MIGRATION_DATABASE_URL`) in `backend/.env`, take Neon PITR snapshot, and verify `uvicorn` startup as `revy_app_user` (Neon already at `f5a6b7c8d9e0`) | [PHASE4_PHASE3_CLOSURE_CHECKLIST.md](file:///c:/Users/kavav/OneDrive/Desktop/REVY/Revy_Portal/docs/phase4/PHASE4_PHASE3_CLOSURE_CHECKLIST.md), [backend/migrate.sh](file:///c:/Users/kavav/OneDrive/Desktop/REVY/Revy_Portal/backend/migrate.sh) | **`Blocked`** *(Missing `.env` role passwords)* |
| **P4-OPS-03** | Interactive Chrome DevTools / Playwright Browser E2E Execution against isolated PG 18.6 | Phase 3 Closure Workstream 3 (`DevToolsActivePort ENOENT` blocker) | **`NOT_VERIFIED`** (Requires active Chrome remote debugging or headless E2E runner) |
| **P4-OPS-04** | Pre-Existing Legacy Backend Test Suite Alignment (Lead `'New'` vs `'Enquiry'`, 7-stage vs 6-stage Opp specs, user-module `isEnabled`, SQLite fixture isolation) | `backend/tests/` (`PHASE3_REGRESSION_ANALYSIS.md`) | Unapproved QA cleanup candidate |

### Group B — Unapproved Functional Feature Candidates *(Gated on `D-01..D-14`)*

| Candidate ID | Spec Stream | Source Reference | Blocking Decisions | Status |
| :--- | :--- | :--- | :--- | :--- |
| **P4-FN-01** | **Phase 5B — Laboratory & LIMS Commercial Handoff** (`PO Received` -> Lab Order, LMS Sample Incoming, barcoded intake `SMP-xxxxx`, FS/WWT/BMP/SMA bench worksheets, 3-tier approval hierarchy, disposal tracking) | [.gsd/SPEC.md](file:///c:/Users/kavav/OneDrive/Desktop/REVY/Revy_Portal/.gsd/SPEC.md) §4, [.gsd/ROADMAP.md](file:///c:/Users/kavav/OneDrive/Desktop/REVY/Revy_Portal/.gsd/ROADMAP.md) §5B | `D-01`, `D-03`, `D-06` | **`UNAPPROVED / GATED`** |
| **P4-FN-02** | **Consultancy Activation & Consultant Assignment** (delivery milestone sign-offs triggered via authorized handoff) | [.gsd/SPEC.md](file:///c:/Users/kavav/OneDrive/Desktop/REVY/Revy_Portal/.gsd/SPEC.md) §4.2 | `D-02` | **`UNAPPROVED / GATED`** |
| **P4-FN-03** | **Phase 5C — Product Orders & Inventory Management (IMS)** (`ims_products` canonical SKU master, MOQs, `crm_product_orders` PO verification, repeat orders, inventory movement ledger & dispatch challan) | [.gsd/SPEC.md](file:///c:/Users/kavav/OneDrive/Desktop/REVY/Revy_Portal/.gsd/SPEC.md) §4.5, [.gsd/ROADMAP.md](file:///c:/Users/kavav/OneDrive/Desktop/REVY/Revy_Portal/.gsd/ROADMAP.md) §5C | `D-01`, `D-07` | **`UNAPPROVED / GATED`** |
| **P4-FN-04** | **Phase 5D — Commercial Billing, Statutory Tax Invoicing & Payments** (`billing_invoices`, `billing_invoice_items`, `billing_payments`, `billing_payment_allocations`, statutory numbering, HSN/SAC GST rules, UTR reconciliation) | [.gsd/SPEC.md](file:///c:/Users/kavav/OneDrive/Desktop/REVY/Revy_Portal/.gsd/SPEC.md) §4.6, [.gsd/ROADMAP.md](file:///c:/Users/kavav/OneDrive/Desktop/REVY/Revy_Portal/.gsd/ROADMAP.md) §5D | `D-09`, `D-10` | **`UNAPPROVED / GATED`** |
| **P4-FN-05** | **Reporting Snapshot Policy & Pipeline Definition Reconciliation** | [.gsd/SPEC.md](file:///c:/Users/kavav/OneDrive/Desktop/REVY/Revy_Portal/.gsd/SPEC.md) §3.1–3.4 | `D-11..D-14` *(must be reconciled with shipped 7-stage Opportunity pipeline & `P3-DEC-01..07`)* | **`UNAPPROVED / GATED`** |
