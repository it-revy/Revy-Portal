# REVY Portal — Phase 4 Stage E UAT Handover & Readiness Plan

**Document ID:** `PHASE4_UAT_HANDOVER_READINESS`  
**Date:** 2026-12-05  
**Current UAT Status:** **`NOT_READY_FOR_UAT`** *(Blocked on `BLK-01` Neon runtime credentials, `D-01`–`D-14` written approvals, and authorized functional implementation of `WP-4.1`–`WP-4.5`.)*

---

## 1. Entry Prerequisites Before UAT Can Start

1. **`WP-4.0` Technical Closure (`BLK-01`):** `backend/.env` uses `revy_app_user` (`DATABASE_URL`) and `revy_migration_owner` (`MIGRATION_DATABASE_URL`), Neon PITR `T0` is recorded, live FastAPI boots cleanly against Neon (`SELECT current_user = 'revy_app_user'`), and live-Neon browser E2E passes.
2. **Written Business Approvals:** Signed `D-01`–`D-14` (or explicit scoped UAT release covering e.g. `WP-4.3` first after `D-01` & `D-02` sign-off).
3. **Implemented & Tested Code + Migrations:** All in-scope migrations applied cleanly to UAT/Neon as `revy_migration_owner` with zero unhandled defects or high/critical security findings.

---

## 2. UAT Role-Based Test Account Matrix *(Non-Production / Isolated Accounts)*

| Persona / Role Code | Purpose in Phase 4 UAT | Module Access | Expected Negative Guards to Validate |
|---|---|---|---|
| `CRM_SALES_EXECUTIVE` | Lead, Opp, Draft Quote & Draft Consultancy initiation | `CRM` | Blocked (`403`) from Consultancy activation (`D-02`), LIMS physical receipt (`D-03`), GST invoice issue (`D-09`), CRM audit logs (`P3-DEC-07`). |
| `CRM_SALES_MANAGER` | Pipeline review, PO verification (if `D-01.b` approved), Reopen (per `D-14`) | `CRM` | Blocked from `crm.user.manage`, `crm.catalogue.manage`, `crm.audit.view`, and Consultancy activation (`D-02`). |
| `CRM_ADMIN` | CRM Catalogue, Company Signature, CRM Audit viewer, PI reconciliation | `CRM` | Blocked from BMS audit logs (`/api/v1/audit-logs`) if no BMS role. |
| `OPERATIONS_HEAD` / `DIRECTOR` | `Draft -> Active` Consultancy activation, Lead Consultant assignment, Milestone sign-off | `CRM` / Global | `DIRECTOR` without explicit `CRM_ADMIN` remains blocked from `/crm/audit-logs` (`P3-DEC-07`). |
| `LMS_TEAM` / `LMS_SUPERVISOR` / `LMS_RD_HEAD` / `LMS_ADMIN` | `WP-4.1` Physical Receipt (`SMP-xxxxx`), FS/WWT/BMP/SMA worksheets, 3-tier release | `LMS` | Strictly isolated from CRM commercial editing; 3-tier segregation enforced. |
| `IMS_STORE_EXECUTIVE` / `IMS_INVENTORY_MANAGER` / `IMS_ADMIN` | `WP-4.2` SKU lookup, MOQ check, PO verification, stock movement, dispatch | `IMS` | Reject below-MOQ or pre-PO product orders. |
| `CRM_FINANCE_MANAGER` / Billing Finance | `WP-4.4` Statutory GST tax invoices & UTR reconciliation; `WP-4.5` revenue review | `CRM` (RO) / `BILLING` | Read-only on CRM quotes/PIs (`is_crm_commercial_writer=False`); `crm_proforma_invoices` untouched. |
| `IT_ADMIN` | User/module assignment & BMS/Platform supervision | Global (non-CRM-audit) | Blocked from explicit `CRM_ADMIN`-only `/crm/audit-logs` unless holding `CRM_ADMIN`. |

---

## 3. Target UAT Acceptance Scenarios *(To Be Executed After Scope Implementation)*

- **UAT-00 (`WP-4.0` Baseline on Neon):** Health check (`200`), `current_user = revy_app_user`, Phase 3 Quotation Activation -> Atomic Immutable PI -> Read-Only PI view -> Bidirectional Audit isolation.
- **UAT-01 (`WP-4.3` Consultancy & `D-01` PO Gate):** Attempt `Route to Workstreams` pre-PO -> blocked `409`; authorized actor verifies `PO Received`; Sales creates `Draft` Consultancy; Sales blocked from activating; Director / Ops Head assigns Lead Consultant & activates; milestone completion & audit verified.
- **UAT-02 (`WP-4.1` LIMS — Gated on `D-03`, `D-06`, `EXT-05`):** CRM Lab Order -> `LMS Sample Incoming` -> Lab Admin physical receipt (`SMP-xxxxx`) -> FS/WWT/BMP/SMA worksheet -> 3-tier approval -> bio-disposal.
- **UAT-03 (`WP-4.2` IMS — Gated on `D-07`, `EXT-02`):** Verified SKU selection, below-MOQ rejection, customer PO verification, concurrent stock reservation, dispatch challan.
- **UAT-04 (`WP-4.4` Billing — Gated on `D-09`, `D-10`, `EXT-03`, `EXT-04`):** Consecutive GST invoice issuance (`billing_invoices`), HSN/SAC tax computation, payment receipt + UTR reconciliation without altering `crm_proforma_invoices`.
- **UAT-05 (`WP-4.5` Snapshots & Closure — Gated on `D-11`–`D-14`):** Currency-grouped pipeline/won reports, historical snapshot capture, approved Opportunity closure & reopen restatement audit.
