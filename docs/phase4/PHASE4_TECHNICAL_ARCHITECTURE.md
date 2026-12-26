# Phase 4 — Candidate Technical Architecture *(Pre-Approval Reference Only)*

> [!NOTE]
> This architecture describes how existing repository foundations (`modules/`, `audit/`, `crm/`, PostgreSQL least-privilege roles) constrain any approved Phase 4 module. **No DDL, models, or endpoints defined here are approved for implementation.**

---

## 1. Architectural Invariants Inherited from Phase 3

Any Phase 4 module introduced into the FastAPI (`backend/app/`) + PostgreSQL + React 19 (`frontend/`) architecture MUST preserve these non-negotiable Phase 3 controls:

1. **Database Role & Privilege Separation (`Workstream C` & `D`):**
   - Schema DDL, triggers, and `SECURITY DEFINER` routines execute exclusively as `revy_migration_owner` via `backend/migrate.sh` (`alembic upgrade head`).
   - FastAPI runtime connects strictly as non-owner `revy_app_user` (`init_db()` prohibited on PostgreSQL; `verify_alembic_schema()` enforces exact Alembic head match).
   - New tables created in Phase 4 migrations MUST explicitly classify and grant least-privilege `revy_app_user` ACLs (e.g., `SELECT`/`INSERT` only for ledger/movement/allocation logs, immutable trigger guards on statutory tax invoices and payment allocations).
2. **Proforma Invoice vs Statutory Tax Invoice Separation (`.gsd/SPEC.md` §3.3 & `P3-DEC-06`):**
   - CRM Proforma Invoices (`crm_proforma_invoices`, `crm_proforma_invoice_revisions`) are commercial pre-tax/PI offers tied to activated Quotations and remain **permanently immutable** (`trg_pi_*`).
   - Future Phase 5D tax invoices (`billing_invoices`, `billing_invoice_items`, `billing_payments`, `billing_payment_allocations`) must live in separate billing tables/modules with their own consecutive statutory invoice numbering, HSN/SAC rates, and immutable database triggers — **never mutating CRM PI records into tax invoices**.
3. **Strict Operational Boundary (`Sales Hub -> Downstream`):**
   - Lead qualification, Opportunity stage movement, and Quotation activation MUST NOT silently auto-create Lab Orders, sample intake records (`crm_sample_submissions`), stock movements, or statutory invoices (`D-01`, `.gsd/SPEC.md` §2.3).
   - Downstream creation must require explicit verification/trigger gates (e.g., verified `PO Received` state + authorized actor role).
4. **Module-Scoped RBAC & Isolated Audit Trails (`P3-DEC-07`):**
   - New operational domains (`LIMS`, `IMS`, `BILLING`) should register explicit module metadata (`backend/app/modules/`), module roles/permissions, and populate `audit_logs.application` cleanly rather than mixing into Breakfast (`BREAKFAST`) or CRM (`CRM`) audit views.

---

## 2. Existing Placeholder & Anchor Tables Observed in Schema (`e4f5a6b7c8d9`)

Current schema already contains early/placeholder CRM structures that any future Phase 4 design must evaluate (reuse vs cleanly replace/extend):
- `crm_sample_submissions`, `crm_sample_tests`, `crm_sample_types`, `crm_testing_methods`, `crm_testing_charges`
- `crm_consulting_engagements`, `crm_milestones`
- `crm_product_transactions`
- `crm_services`, `crm_packages`, `crm_package_versions`, `crm_tax_configurations`, `crm_currencies`

Before Phase 5B/5C/5D implementation is authorized, architecture review must decide whether to normalize new tables (`ims_products`, `crm_product_orders`, `billing_*`) around these existing anchors or migrate legacy placeholder tables safely.

---

## 3. Target Integration Flow *(Proposed — Gated on `D-01..D-10`)*

```mermaid
flowchart LR
    Q["Activated Quotation + Issued PI (Phase 3 Preserved)"] --> PO["Verified Opportunity Sub-Status: PO Received (D-01)"]
    PO -->|Sample Testing + D-03| LIMS["Lab Order & LMS Sample Incoming (SMP-xxxxx -> 3-Tier D-06)"]
    PO -->|Products + D-07| IMS["Customer PO Verify -> ims_products & Dispatch Challan"]
    PO -->|Consultancy + D-02| CON["Consultant Assignment & Milestones"]
    Q -->|Finance Trigger + D-09/D-10| BILL["Statutory Tax Invoice (billing_invoices) & UTR Payments"]
```
