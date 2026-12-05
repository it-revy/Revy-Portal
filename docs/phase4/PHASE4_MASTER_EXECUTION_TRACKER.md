# Phase 4 — Master Execution Tracker

**Last Updated:** 2026-12-05T15:20:00+05:30  
**Current Alembic Head (Repo & Live Neon):** `f5a6b7c8d9e0` (`71/71` tables)  
**Overall Phase 4 Status:** **`PHASE4_BLOCKED_PENDING_BUSINESS_APPROVAL`** *(WP-4.3 technical design & focused approval request complete; open `WP-4.0` `.env` credential blocker `BLK-01`)*

---

## 1. Phase 4 Execution Tracker

| Work Package | Task | Owner | Dependency | Approval Status | Implementation Status | Testing Status | Blocker | Evidence | Completion Date |
|---|---|---|---|---|---|---|---|---|---|
| **WP-4.0** | Neon DB schema, roles, triggers & data verification | Engineering / DBA | None | Authorized (Read-only) | **Completed** | **Verified** | None | Live Neon PG `18.7`: `f5a6b7c8d9e0`, `71/71` tables owned by `revy_migration_owner`, `revy_app_user` grants, `9/9` triggers `'O'`, `3/3` `SECURITY DEFINER`, `0` CRM rows, active BMS rows (`users=73`, `audit_logs=1326`) | 2026-12-05 |
| **WP-4.0** | Production security & quality hardening (fail-closed `JWT_SECRET`/DB guard, storage path traversal, Azure fail-closed, signature ext+MIME, `Decimal` revenue sum quantization) | Senior Full-Stack / Security | None | Authorized (Sec. 10) | **Implemented** | **Verified** | None | `config.py`, `main.py`, `files/storage.py`, `invoice_service.py`, `crm/service.py`, `test_phase4_wp40_security_hardening.py` (`47 passed, 14 skipped` targeted; `301 passed, 40 failed, 14 skipped` full suite; `oxlint` `0` errors; `vite build` `2036` modules) | 2026-12-05 |
| **WP-4.0** | Isolated interactive Chrome E2E verification | QA Lead / Engineering | None | Authorized | **Completed** *(local stack)* | **Verified** *(local)* | `BLK-01` for live Neon E2E | Chrome `158.0.8127.91` headless CDP (`--user-data-dir` in scratch): `7/7` E2E checks passed (`0` console/page/`5xx` errors) | 2026-12-05 |
| **WP-4.0** | Configure `revy_app_user` (`DATABASE_URL`) & `revy_migration_owner` (`MIGRATION_DATABASE_URL`), capture Neon PITR `T0`, verify `uvicorn` boot on Neon | Database Owner | DB Owner credentials (`EXT-01`) | Handover Request Sent (`PHASE4_DB_OWNER_HANDOVER.md`) | **Blocked** *(Awaiting Owner)* | **Pending** | `BLK-01` (`backend/.env` uses `neondb_owner`, `MIGRATION_DATABASE_URL` unset) | [PHASE4_DB_OWNER_HANDOVER.md](file:///c:/Users/kavav/OneDrive/Desktop/REVY/Revy_Portal/docs/phase4/PHASE4_DB_OWNER_HANDOVER.md) + `check_neon_readonly.py` (`2026-12-05`) | — |
| **WP-4.0** | Reconcile `D-11`/`D-12`/`D-14` code divergences (`service.py` vs `schema.py`, stale UI labels, unreachable quote methods) & `40` legacy tests (`P4-OPS-04`) | Engineering / Product | `D-11`, `D-12`, `D-14` | **Approval Requested** (`PHASE4_MANAGEMENT_APPROVAL_REQUEST.md`) | **Blocked** | **Verified** (`40` reproduced) | `BLK-03`, `BLK-04`, `BLK-05` | Full suite `40 failed, 301 passed, 14 skipped` (`task-365`, `2026-12-05`) | — |
| **WP-4.1** | Phase 5B — LIMS Commercial Handoff & Bench Workflows | Engineering / R&D Head | `WP-4.0`, `D-01`, `D-03`, `D-06`, `EXT-05` | **Approval & Dataset Requested** (`D-01`, `D-03`, `D-06`, `EXT-05`) | **Not Started** | **Not Started** | `D-01`, `D-03`, `D-06` + `EXT-05` worksheet schemas | [PHASE4_MANAGEMENT_APPROVAL_REQUEST.md](file:///c:/Users/kavav/OneDrive/Desktop/REVY/Revy_Portal/docs/phase4/PHASE4_MANAGEMENT_APPROVAL_REQUEST.md) | — |
| **WP-4.2** | Phase 5C — Product Orders & IMS | Engineering / Commercial Head | `WP-4.0`, `D-01`, `D-07`, `EXT-02` | **Approval & Dataset Requested** (`D-01`, `D-07`, `EXT-02`) | **Not Started** | **Not Started** | `D-01`, `D-07` + `EXT-02` canonical SKU Master | [PHASE4_MANAGEMENT_APPROVAL_REQUEST.md](file:///c:/Users/kavav/OneDrive/Desktop/REVY/Revy_Portal/docs/phase4/PHASE4_MANAGEMENT_APPROVAL_REQUEST.md) | — |
| **WP-4.3** | Consultancy Activation & Milestones | Engineering / Ops Head | `WP-4.0`, `D-01`, `D-02` | **Focused Approval Requested** (`PHASE4_WP43_APPROVAL_REQUEST.md`) | **Design Complete (Code Locked)** | **Baseline Verified** (`11` legacy tests pass; new gate unbuilt) | `D-01`, `D-02`, `BLK-01` | [PHASE4_WP43_TECHNICAL_DESIGN.md](file:///c:/Users/kavav/OneDrive/Desktop/REVY/Revy_Portal/docs/phase4/PHASE4_WP43_TECHNICAL_DESIGN.md) & [PHASE4_WP43_APPROVAL_REQUEST.md](file:///c:/Users/kavav/OneDrive/Desktop/REVY/Revy_Portal/docs/phase4/PHASE4_WP43_APPROVAL_REQUEST.md) | — |
| **WP-4.4** | Phase 5D — Statutory Billing, GST & UTR Payments | Engineering / CFO | `WP-4.0`, `D-09`, `D-10`, `EXT-03`, `EXT-04` | **Approval & Spec Requested** (`D-09`, `D-10`, `EXT-03`, `EXT-04`) | **Not Started** | **Not Started** | `D-09`, `D-10` written Finance specs | [PHASE4_MANAGEMENT_APPROVAL_REQUEST.md](file:///c:/Users/kavav/OneDrive/Desktop/REVY/Revy_Portal/docs/phase4/PHASE4_MANAGEMENT_APPROVAL_REQUEST.md) | — |
| **WP-4.5** | Historical Revenue Snapshots & Hardening | Engineering / CFO / MD | `WP-4.0`, `D-11`–`D-14` | **Approval Requested** (`D-11`–`D-14`) | **Not Started** | **Not Started** | `D-11`, `D-12`, `D-13`, `D-14` | [PHASE4_MANAGEMENT_APPROVAL_REQUEST.md](file:///c:/Users/kavav/OneDrive/Desktop/REVY/Revy_Portal/docs/phase4/PHASE4_MANAGEMENT_APPROVAL_REQUEST.md) | — |

---

## 2. Authorization & Handover Package Readiness (`2026-12-05`)

- **Approval Packages Prepared:**
  - Full Phase 4 Management Approval Request: [PHASE4_MANAGEMENT_APPROVAL_REQUEST.md](file:///c:/Users/kavav/OneDrive/Desktop/REVY/Revy_Portal/docs/phase4/PHASE4_MANAGEMENT_APPROVAL_REQUEST.md)
  - Focused `WP-4.3` (`D-01` & `D-02`) Approval Request: [PHASE4_WP43_APPROVAL_REQUEST.md](file:///c:/Users/kavav/OneDrive/Desktop/REVY/Revy_Portal/docs/phase4/PHASE4_WP43_APPROVAL_REQUEST.md)
  - `WP-4.3` Technical Architecture & Implementation Design: [PHASE4_WP43_TECHNICAL_DESIGN.md](file:///c:/Users/kavav/OneDrive/Desktop/REVY/Revy_Portal/docs/phase4/PHASE4_WP43_TECHNICAL_DESIGN.md)
  - Database Owner Technical Handover Request: [PHASE4_DB_OWNER_HANDOVER.md](file:///c:/Users/kavav/OneDrive/Desktop/REVY/Revy_Portal/docs/phase4/PHASE4_DB_OWNER_HANDOVER.md)
  - Authoritative Decision Register: [PHASE4_DECISION_APPROVAL_MATRIX.md](file:///c:/Users/kavav/OneDrive/Desktop/REVY/Revy_Portal/docs/phase4/PHASE4_DECISION_APPROVAL_MATRIX.md)
  - Repository & Governance Initial Audit: [PHASE4_INITIAL_AUDIT_REPORT.md](file:///c:/Users/kavav/OneDrive/Desktop/REVY/Revy_Portal/docs/phase4/PHASE4_INITIAL_AUDIT_REPORT.md)
  - API, RBAC Matrix & Audit Event Register: [PHASE4_API_RBAC_AUDIT_REGISTER.md](file:///c:/Users/kavav/OneDrive/Desktop/REVY/Revy_Portal/docs/phase4/PHASE4_API_RBAC_AUDIT_REGISTER.md)
  - Stage E UAT Handover & Readiness Plan: [PHASE4_UAT_HANDOVER_READINESS.md](file:///c:/Users/kavav/OneDrive/Desktop/REVY/Revy_Portal/docs/phase4/PHASE4_UAT_HANDOVER_READINESS.md)
- **Pending Approvers & Decisions:**
  - **Managing Director & Head of Sales:** `D-01` (`PO Received` gate), `D-04`/`D-05`/`D-08` (confirm N/A), `D-11` (7-stage vs 6-stage funnel + `Won` rule), `D-12` (`P3-DEC-01..07` vs `D-12.2`/`D-12.5`), `D-14` (reopen RBAC/limits/restatement).
  - **Managing Director & Operations Head:** `D-02` (Consultancy activation, lead consultant & milestone authority).
  - **CFO / Finance Manager:** `D-13` (revenue valuation basis, FX policy, snapshot schedule), `D-09` & `D-10` (written Finance policy & specs `EXT-03`, `EXT-04`).
  - **R&D Head / Lab Admin:** `D-03` & `D-06` + `EXT-05` (`FS`/`WWT`/`BMP`/`SMA` bench worksheet templates & disposal SOP).
  - **Head of Commercial / MD:** `D-07` + `EXT-02` (canonical `ims_products` SKU Master & MOQ dataset).
- **Database Owner Action Required (`BLK-01` / `EXT-01`):**
  1. Update `DATABASE_URL` in `backend/.env` to `revy_app_user` (`ep-bold-mud-b5210bnt-pooler.c-7.us-east-2.aws.neon.tech/neondb`, `sslmode=require`) via approved secure channel.
  2. Update `MIGRATION_DATABASE_URL` in `backend/.env` to `revy_migration_owner` (`ep-bold-mud-b5210bnt.c-7.us-east-2.aws.neon.tech/neondb`, `sslmode=require`).
  3. Capture and confirm Neon PITR recovery point **`T0`** prior to any DB-changing operation.
- **Work Package Authorization Status:**
  - `WP-4.0 Part A` (Security/QA hardening complete; DB runtime verification awaiting `EXT-01`)
  - `WP-4.0 Part B` (Code/test cleanup blocked on `D-11`, `D-12`, `D-14`)
  - `WP-4.1`–`WP-4.5`: **Locked (`0` functional packages authorized)**; **`WP-4.3` (Consultancy)** is recommended as the **first functional package** once `D-01`, `D-02`, and `BLK-01` are cleared.
- **Immediate Next Actions:**
  1. Receive **Database Owner** confirmation of `backend/.env` update + Neon `T0` PITR timestamp -> Engineering runs live Neon FastAPI boot (`SELECT current_user = 'revy_app_user'`) + `verify_alembic_schema()` + live-Neon Chrome E2E.
  2. Obtain signed decisions from **Management (`D-01`–`D-14`)** and external specifications (`EXT-02`–`EXT-05`) to unlock `WP-4.3` / `WP-4.0 Part B` and subsequent functional workstreams.

---

## 3. Blocker Management Register *(Section 13 Governance Standard)*

| Blocker ID | Work Package | Description | Type | Responsible Party | Required Evidence | Status | Impact | Next Action |
|---|---|---|---|---|---|---|---|---|
| **`BLK-01` (`EXT-01`)** | `WP-4.0`, All Deployments | `backend/.env` still uses `neondb_owner`, `MIGRATION_DATABASE_URL` is unset, and Neon PITR `T0` is unconfirmed | Technical / External | Database Owner | Updated `.env` (`revy_app_user` + `revy_migration_owner`), `T0` UTC confirmation, live `SELECT current_user = 'revy_app_user'`, `uvicorn` health `200`, live-Neon E2E | **Open** | Blocks `WP-4.0` live-Neon closure & all migrations | Execute [PHASE4_DB_OWNER_HANDOVER.md](file:///c:/Users/kavav/OneDrive/Desktop/REVY/Revy_Portal/docs/phase4/PHASE4_DB_OWNER_HANDOVER.md) |
| **`BLK-02` (`EXT-06`)** | `WP-4.0` Live-Neon E2E | Default-profile Chrome CDP `DevToolsActivePort` missing; isolated headless Chrome passed locally | Technical | QA Lead / Environment Owner | Headless isolated Chrome E2E run against live Neon post-`BLK-01` | **Open** *(Local Mitigated)* | Delays live-Neon UI verification | Re-run isolated CDP E2E once `BLK-01` closes |
| **`D-01`** | `WP-4.1`, `WP-4.2`, `WP-4.3` | No written `PO Received` commitment gate & `route_opportunity_requirements()` authorization | Business | Managing Director / Head of Sales | Signed choices `D-01.a`–`D-01.e` | **Open** | Blocks LIMS/IMS/Consultancy routing gate (`service.py#L5109`) | Sign [PHASE4_WP43_APPROVAL_REQUEST.md](file:///c:/Users/kavav/OneDrive/Desktop/REVY/Revy_Portal/docs/phase4/PHASE4_WP43_APPROVAL_REQUEST.md) |
| **`D-02`** | `WP-4.3` | No written Consultancy activation (`Draft -> Active`), `OPERATIONS_HEAD` role, consultant assignment, or milestone sign-off approval | Business | Managing Director / Operations Head | Signed choices `D-02.a`–`D-02.f` | **Open** | Locks `WP-4.3` implementation despite complete design | Sign [PHASE4_WP43_APPROVAL_REQUEST.md](file:///c:/Users/kavav/OneDrive/Desktop/REVY/Revy_Portal/docs/phase4/PHASE4_WP43_APPROVAL_REQUEST.md) |
| **`D-03`, `D-06` (`EXT-05`)** | `WP-4.1` (LIMS) | Missing LIMS two-step intake approval, 3-tier hierarchy sign-off, and `FS`/`WWT`/`BMP`/`SMA` bench worksheet templates | Business / External | R&D Head / Lab Admin | Written sign-off + worksheet schema package (`EXT-05`) | **Open** | Blocks all `WP-4.1` LIMS implementation | Deliver `EXT-05` & sign [PHASE4_MANAGEMENT_APPROVAL_REQUEST.md](file:///c:/Users/kavav/OneDrive/Desktop/REVY/Revy_Portal/docs/phase4/PHASE4_MANAGEMENT_APPROVAL_REQUEST.md) |
| **`D-04`, `D-05`, `D-08`** | Governance / Traceability | Decision IDs absent from repository sources; formal N/A or spec confirmation required | Business | MD / Technical PM | Written N/A confirmation or new specifications | **Open** | Traceability ambiguity | Confirm N/A in [PHASE4_MANAGEMENT_APPROVAL_REQUEST.md](file:///c:/Users/kavav/OneDrive/Desktop/REVY/Revy_Portal/docs/phase4/PHASE4_MANAGEMENT_APPROVAL_REQUEST.md) |
| **`D-07` (`EXT-02`)** | `WP-4.2` (IMS) | Canonical `ims_products` SKU Master & MOQ dataset missing | Business / External | Head of Commercial / MD | Official SKU/UoM/MOQ/price CSV/Excel (`EXT-02`) + PO rules | **Open** | Blocks all `WP-4.2` IMS implementation | Supply `EXT-02` & sign approval |
| **`D-09`, `D-10` (`EXT-03`, `EXT-04`)** | `WP-4.4` (Billing) | Missing written Finance GST/HSN/SAC, consecutive statutory invoice series, and UTR reconciliation rules | Business / External | CFO / Finance Manager | Written Finance statutory billing & UTR policies (`EXT-03`, `EXT-04`) | **Open** | Blocks all `WP-4.4` billing & payment work | Deliver Finance specs & sign approval |
| **`D-11`, `D-12`, `D-13`, `D-14`** | `WP-4.0 Part B`, `WP-4.5` | Funnel (7 vs 6 stages), Quote pre-approval/send evidence, Revenue FX/snapshot cadence, and Reopen RBAC (`CRM_SALES_MANAGER`, `PI Issued` bug) unresolved | Business | MD / Head of Sales / CFO | Written policy decisions & `P4-OPS-04` test disposition | **Open** | Blocks `BLK-03..07`, `32` legacy tests, and `WP-4.5` snapshots | Sign [PHASE4_MANAGEMENT_APPROVAL_REQUEST.md](file:///c:/Users/kavav/OneDrive/Desktop/REVY/Revy_Portal/docs/phase4/PHASE4_MANAGEMENT_APPROVAL_REQUEST.md) |
