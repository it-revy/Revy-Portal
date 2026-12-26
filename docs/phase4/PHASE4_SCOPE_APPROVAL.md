# Phase 4 — Scope & Dependency Approval Matrix

**Verification Date:** 2026-12-05  
**Governance Rule:** Documenting a requirement does **not** authorize implementation. Live laboratory intake, inventory movements, invoice generation, taxation automation, and payment processing remain **strictly prohibited** until explicit business policies and scope are approved.

---

## 1. Scope Classification Across All Phase 4 Candidates

### Category 1: Approved Implementation Scope
- **Currently Approved Functional Workstreams:** **NONE (`0` functional workstreams authorized).**
- **Safe Non-Functional / Operational Actions Permitted Only With Owner Input:** Configuring `backend/.env` (`revy_app_user` + `MIGRATION_DATABASE_URL`) and executing read-only/interactive verification once credentials and Chrome debugging are provided (`WP-4.0` prerequisites).

### Category 2: Pending Business Approval *(Blocked on `D-01`–`D-14`)*
| Workstream | Candidate Items | Required Business Approvals | Code Anchors Affected |
|---|---|---|---|
| **Opportunity & Quotation Lifecycle** | Reconcile 6-stage vs 7-stage funnel (`D-11`); clarify `D-12.2` Manager approval & `D-12.5` sending evidence vs `P3-DEC-01..07`; fix `reopenStage="PI Issued"` & reopening role policy (`D-14`); decide disposition of `40` legacy test failures (`P4-OPS-04`). | Managing Director, Head of Sales, CRM Admin (`D-11`, `D-12`, `D-14`) | `backend/app/crm/model.py`, `schema.py`, `service.py`, `commercial_service.py`, `router.py`, `frontend/src/modules/crm/components/OpportunityDetailModal.jsx` |
| **Revenue Reporting & Snapshots** | Approve reporting valuation basis (`estimated_value` vs activated PI total), FX conversion/no-FX policy, periodic snapshot schedule/retention, and closed-period restatement on Opportunity reopen (`D-13`, `D-14`). | CFO / Finance Manager, Head of Sales (`D-13`, `D-14`) | `backend/app/crm/service.py#L5563`, `crm_currencies`, future snapshot tables |
| **Consultancy** | Define `Draft -> Active` engagement activation gate (`Director` / `Operations Head`), lead-consultant assignment, milestone sign-offs, and `PO Received` gating (`D-01`, `D-02`). | Managing Director / Operations Head (`D-01`, `D-02`) | `crm_consulting_engagements`, `crm_milestones`, `service.py#L5109` (`route_opportunity_requirements`) |

### Category 3: Deferred Future Scope *(Document Only — Do Not Implement)*
| Workstream | Deferred Scope (`Layer 2`) | Reason / Gating Policy | Guardrail |
|---|---|---|---|
| **LIMS (Laboratory)** | Explicit `PO Received` -> Lab Order creation, `LMS Sample Incoming` queue, barcoded `SMP-xxxxx` physical receipt by Lab Admin, FS/WWT/BMP/SMA bench worksheets, 3-tier approval (`Analyst -> Supervisor -> R&D Head -> Lab Admin Dispatch`), sample-out & bio-disposal tracking. | Gated on `D-01`, `D-03`, `D-06` and `LMS` module activation (`init_modules.py#L50`). | **Prohibited:** No live lab intake, worksheets, or auto-created sample records. |
| **IMS / Product Management** | Canonical `ims_products` SKU Master (SKUs, UoM, MOQs, base pricing), `crm_product_orders` customer PO verification, repeat orders, inventory movement ledger, and dispatch challan logging. | Gated on `D-01`, `D-07` (canonical SKU & MOQ master dataset not supplied) and `IMS` module activation (`init_modules.py#L57`). | **Prohibited:** No inventory movement, stock deduction, or product ordering code. |
| **Statutory Billing & Payments** | `billing_invoices`, `billing_invoice_items`, `billing_payments`, `billing_payment_allocations`, consecutive statutory GST invoice numbering, HSN/SAC tax rules, payment receipt generation, and UTR reconciliation. | Gated on `D-09`, `D-10` written Finance specification. | **Prohibited:** No tax invoice generation, GST billing automation, or payment processing; never mutate `crm_proforma_invoices` (`trg_pi_*`). |

### Category 4: External Prerequisites
1. **Permanent Least-Privilege `.env` Credentials (Database Owner):** Provide `revy_app_user` password (`DATABASE_URL`) and `revy_migration_owner` password (`MIGRATION_DATABASE_URL` on direct non-pooler Neon host) for `backend/.env`.
2. **Chrome Remote Debugging / E2E Environment (QA / Environment Owner):** Enable `chrome://inspect/#remote-debugging` (`DevToolsActivePort`) or approve Playwright installation to complete Phase 3 interactive UI E2E (`E2E-AUTH-01`..`E2E-RBAC-AUDIT-01`).
3. **Canonical Master Datasets & Written Finance Rules (Leadership):**
   - Official SKU Master, UoM, MOQ, and base price dataset (`D-07`).
   - Written GST/HSN/SAC, statutory invoice series, and UTR payment allocation rules (`D-09`, `D-10`).
   - Written LIMS bench worksheet schemas for FS, WWT, BMP, and SMA (`D-06`).
4. **Neon PITR Snapshot Before Any Future DDL:** Mandatory Neon branch/PITR snapshot before any Phase 4 Alembic migration downstream of `f5a6b7c8d9e0` (preserving existing `73` users, `1,326` audit logs, and BMS records).

### Category 5: Technical Dependencies
1. **Runtime Role Separation Verification (`WP-4.0`):** Confirm FastAPI boots cleanly against Neon as `revy_app_user` (`SELECT current_user = 'revy_app_user'`), `verify_alembic_schema()` returns `['f5a6b7c8d9e0']`, and `ensure_roles_and_permissions()` / `ensure_modules_and_memberships()` succeed under `revy_app_user` grants.
2. **Legacy Anchor Table Disposition:** Evaluate whether existing Phase 1 placeholder tables (`crm_consulting_engagements`, `crm_sample_submissions`, `crm_sample_tests`, `crm_testing_charges`, `crm_product_transactions`, `crm_milestones`) and `route_opportunity_requirements()` (`service.py#L5109`) should be normalized/migrated or replaced before `WP-4.1..4.3`.
3. **Dead Code & Reopen Validation Alignment:** Remove or deprecate unreachable legacy quotation methods (`service.py#L5632-L6191`) and reconcile `schema.py#L1772` vs `service.py#L5517` (`PI Issued` reopen) once `D-11`/`D-12`/`D-14` are ratified.
4. **Phase 3 Invariant Preservation:** Every future Phase 4 Alembic migration must maintain `0` branches from `f5a6b7c8d9e0`, unqualified DDL (`no public.` prefix), explicit `revy_app_user` least-privilege grants, append-only/immutability triggers where required, and `crm_proforma_invoices` isolation.
