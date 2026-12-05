# Phase 4 — Requirements Traceability Matrix *(Unapproved Candidate Baseline)*

> [!WARNING]
> None of the candidate requirements below are approved for implementation. **`breakfast_temporary_requests` ORM/Alembic schema drift (`71/71` tables)** has already been resolved inside Phase 3 (`f5a6b7c8d9e0`) and removed from open Phase 4 schema-drift debt.

| Candidate Req ID | Domain | Requirement Description | Source Reference | Blocking Gate / Decision | Current Status |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **P4-REQ-01** | Operations / DB | Execute `provision_db_roles.sql` and migrate authorized shared Neon to `f5a6b7c8d9e0` following Neon PITR snapshot | [PHASE3_DEPLOYMENT_READINESS.md](file:///c:/Users/kavav/OneDrive/Desktop/REVY/Revy_Portal/docs/phase3/PHASE3_DEPLOYMENT_READINESS.md) | Explicit Neon Cutover Authorization | **`BLOCKED_SHARED_NEON`** |
| **P4-REQ-03** | QA / Browser UI | Execute interactive Chrome DevTools browser E2E walkthrough across Commercial Workspace, Quotations, PIs, Accounts, RBAC & Audit | Workstream 3 (`E2E-AUTH-01`, `E2E-COMM-01..04`, `E2E-ACC-01`, `E2E-RBAC-AUDIT-01`) | Chrome Remote Debugging / E2E Harness Availability | **`NOT_VERIFIED`** |
| **P4-REQ-04** | QA / Legacy Suite | Align or retire 40 pre-existing legacy Lead/Opportunity/User/Breakfast fixture tests against current contracts | [PHASE3_REGRESSION_ANALYSIS.md](file:///c:/Users/kavav/OneDrive/Desktop/REVY/Revy_Portal/docs/phase3/PHASE3_REGRESSION_ANALYSIS.md) | Product Confirmation | Candidate QA Cleanup |
| **P4-REQ-05** | LIMS (5B) | Explicit `PO Received` -> Lab Order handoff & `LMS Sample Incoming` queue | `.gsd/SPEC.md` §1.2 & §4.1, `.gsd/ROADMAP.md` §5B | **`D-01`**, **`D-03`** | Gated / Document Only |
| **P4-REQ-06** | LIMS (5B) | Physical sample barcode receipt (`SMP-xxxxx`, storage temp, sample condition) by Lab Admin | `.gsd/ROADMAP.md` §5B, `.gsd/SPEC.md` §4.3 | **`D-03`** | Gated / Document Only |
| **P4-REQ-07** | LIMS (5B) | Bench testing worksheets (FS, Wastewater, BMP, SMA), 3-tier approval (`Analyst -> Supervisor -> R&D Head -> Lab Admin Dispatch`), and bio-disposal tracking | `.gsd/ROADMAP.md` §5B, `.gsd/SPEC.md` §4.4 | **`D-06`** | Gated / Document Only |
| **P4-REQ-08** | Consultancy | Consultancy engagement activation, consultant assignment & delivery milestone sign-off | `.gsd/SPEC.md` §4.2 (`crm_consulting_engagements`) | **`D-02`** | Gated / Document Only |
| **P4-REQ-09** | Products / IMS (5C) | Canonical `ims_products` SKU Master (official SKUs, UoM, MOQ, base pricing) & repeat order quick-create | `.gsd/SPEC.md` §4.5, `.gsd/ROADMAP.md` §5C | **`D-07`** | Gated / Document Only |
| **P4-REQ-10** | Products / IMS (5C) | Customer PO verification (`crm_product_orders`), inventory movement ledger & dispatch challan logging | `.gsd/ROADMAP.md` §5C, `.gsd/SPEC.md` §1.2 | **`D-01`**, **`D-07`** | Gated / Document Only |
| **P4-REQ-11** | Billing / GST (5D) | Statutory Tax Invoicing (`billing_invoices`, `billing_invoice_items`), consecutive invoice numbering & HSN/SAC GST rules strictly separate from CRM Proforma Invoices | `.gsd/SPEC.md` §3.3 & §4.6, `.gsd/ROADMAP.md` §5D | **`D-09`**, **`D-10`** | Gated / Document Only |
| **P4-REQ-12** | Payments (5D) | Payment receipts, UTR reconciliation & `billing_payments` / `billing_payment_allocations` ledgers | `.gsd/ROADMAP.md` §5D | **`D-09`**, **`D-10`** | Gated / Document Only |
| **P4-REQ-13** | Analytics / Policy | Reconcile `.gsd/SPEC.md` `D-11..D-14` funnel/snapshot/reopening policies with implemented 7-stage Opportunity funnel & `P3-DEC-01..07` | `.gsd/SPEC.md` §3.1–3.4 | **`D-11..D-14`** | Unresolved Policy |
