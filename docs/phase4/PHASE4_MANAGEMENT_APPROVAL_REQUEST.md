# REVY Portal — Phase 4 Management Approval & Implementation Authorization Request

**Document ID:** `PHASE4_MANAGEMENT_APPROVAL_REQUEST`  
**Date:** 2026-12-05  
**Current Baseline:** Alembic Head `f5a6b7c8d9e0` (`71/71` tables on Neon PostgreSQL `18.7`)  
**Current Governance Status:** **`PHASE4_BLOCKED_PENDING_BUSINESS_APPROVAL`** *(with open `WP-4.0` `.env` credential prerequisite `BLK-01`)*  
**Prepared For:** Managing Director, Head of Sales, Operations Head, CFO / Finance Manager, R&D Head / Lab Admin, Head of Commercial, Database Owner  

> [!IMPORTANT]
> **Authorization Rule:** Documenting technical scope or candidate design options does **not** authorize Phase 4 functional implementation. Live LIMS lab intake, IMS stock/product execution, Consultancy activation, Statutory GST billing, UTR payment reconciliation, and historical revenue snapshots remain **locked** until written business decisions, required external specifications/datasets, and `WP-4.0` runtime credentials are confirmed.

---

## 1. Purpose of Phase 4

Phase 3 established REVY Portal's commercial foundation (Account/Lead/Opportunity/Line-Item Quotation/Atomic Proforma Invoice generation with `SECURITY DEFINER` routines and immutable triggers) and verified schema parity on Neon PostgreSQL `18.7` (`f5a6b7c8d9e0`).

Phase 4 transitions REVY Portal from **commercial quoting** into **controlled downstream operations, statutory finance, and executive reporting**:

1. **Close Remaining Phase 3 / Technical Operational Gaps (`WP-4.0`):** Complete least-privilege Neon runtime connectivity (`revy_app_user` + `revy_migration_owner`), capture a clean recovery point (`T0`), reconcile shipped code vs. legacy Phase 5 specs, and verify live runtime/E2E health.
2. **Gate Operational Handoffs (`D-01`):** Prevent CRM quotations or unverified stage changes from prematurely creating live lab samples, inventory orders, or active consulting deliveries prior to verified `PO Received` commitment.
3. **Deliver Downstream Operational Modules (`WP-4.1`, `WP-4.2`, `WP-4.3`):**
   - **Consultancy (`WP-4.3`):** Controlled Director/Operations activation, lead-consultant assignment, and milestone governance.
   - **Laboratory / LIMS (`WP-4.1`):** Two-step Lab Order -> `LMS Sample Incoming` -> Lab Admin physical receipt (`SMP-xxxxx`), category worksheets (`FS`, `WWT`, `BMP`, `SMA`), 3-tier approval hierarchy, and bio-disposal tracking.
   - **Product Orders & IMS (`WP-4.2`):** Canonical SKU Master, Minimum Order Quantity (MOQ) enforcement, customer PO verification, concurrency-safe stock movements, and dispatch challans.
4. **Deliver Statutory Billing & Payments (`WP-4.4`):** Isolated consecutive GST tax invoicing (`billing_invoices`), HSN/SAC tax computation, payment receipts, and UTR reconciliation without mutating locked CRM Proforma Invoices.
5. **Deliver Historical Revenue Snapshots & Hardening (`WP-4.5`):** Standardized funnel/closure/restatement rules, currency-grouped snapshot engine, and cross-module release hardening.

---

## 2. Current Implementation Status

As verified against the repository and live Neon PostgreSQL `18.7` database on `2026-12-05`:

| Layer | Verified Current State |
|---|---|
| **Neon Database & Schema** | Live Neon PostgreSQL `18.7` (`neondb`) is at Alembic revision `f5a6b7c8d9e0` (`0` branches) with `71/71` tables in `public`, all owned by `revy_migration_owner`. |
| **DB Roles, Grants & Triggers** | `revy_migration_owner` and `revy_app_user` exist (`NOSUPERUSER NOCREATEDB NOCREATEROLE NOBYPASSRLS LOGIN`). `revy_app_user` holds least-privilege grants across `71` tables (plus column-restricted `UPDATE` on `16` columns of `crm_opportunity_quotations`), `9/9` triggers are enabled (`'O'`), and `3/3` `SECURITY DEFINER` routines (`fn_activate_quotation`, `fn_deactivate_quotation`, `fn_reconcile_deactivate_pi`) grant `EXECUTE` to `revy_app_user`. |
| **Live Database Data** | All CRM commercial tables (`accounts`, `leads`, `crm_opportunities`, `crm_opportunity_quotations`, `crm_proforma_invoices`) currently contain **`0` rows**. Platform/BMS tables hold active records (`users=73`, `roles=6`, `employees=25`, `audit_logs=1326`, `breakfast_records=17`, `breakfast_temporary_requests=2`). |
| **Dormant Downstream Modules** | `LMS` (`backend/app/core/init_modules.py#L50`) and `IMS` (`backend/app/core/init_modules.py#L57`) are configured with `is_active=False`. No `billing_invoices`, `billing_payments`, `ims_products`, or normalized LIMS worksheet tables exist. |
| **Placeholder Routing Gap** | `route_opportunity_requirements()` (`backend/app/crm/service.py#L5109-L5189`) currently creates `ConsultingEngagement`, `SampleSubmission(status="Received")`, and `ProductTransaction(status="Pending")` without checking `PO Received` (`D-01`). |
| **Functional Work Packages (`WP-4.1`–`WP-4.5`)** | **Locked (`0` functional work packages approved or started).** |
| **Code Divergences Awaiting Decisions** | `schema.py#L1772` vs `service.py#L5517` (`reopenStage="PI Issued"` mismatch); `service.py#L5481` excludes `CRM_SALES_MANAGER` from reopening; dead Phase 5A quotation methods remain in `service.py#L5632-L6191` while `/submit`, `/approve`, `/share`, `/revise` return `403 ROUTE_RETIRED`; stale 6-stage labels remain in `OpportunityDetailModal.jsx#L32` and `CrmOpportunityEditPage.jsx#L200,L214,L270`. |

---

## 3. WP-4.0 Completed Work *(Technical & Security Hardening + Verification)*

The following non-conflicting technical, security, and verification activities under `WP-4.0` have been completed and verified after the final code edit:

1. **Production Fail-Closed Security Guards:** Added `Settings.validate_production_security()` in [config.py](file:///c:/Users/kavav/OneDrive/Desktop/REVY/Revy_Portal/backend/app/core/config.py) and lifespan enforcement in [main.py](file:///c:/Users/kavav/OneDrive/Desktop/REVY/Revy_Portal/backend/app/main.py) blocking startup in production/staging if `JWT_SECRET` is empty, shorter than 32 characters, or uses development placeholders, or if runtime `DATABASE_URL` uses `neondb_owner`, `revy_migration_owner`, or `postgres@localhost`.
2. **File Storage Path Traversal & Fail-Closed Provider Guards:** Added `LocalStorageProvider._resolve_safe_path()` using `os.path.realpath` and `os.path.commonpath` in [storage.py](file:///c:/Users/kavav/OneDrive/Desktop/REVY/Revy_Portal/backend/app/files/storage.py) to block directory traversal, absolute paths, null bytes, and symlink escapes; changed `AzureBlobStorageProvider` to fail closed with `NotImplementedError`.
3. **Signature Upload Sanitization & Validation:** Updated `upload_signature_image()` in [invoice_service.py](file:///c:/Users/kavav/OneDrive/Desktop/REVY/Revy_Portal/backend/app/crm/invoice_service.py) to sanitize filenames with `os.path.basename` and require both valid extension and matching MIME type.
4. **Precision Monetary Quantization:** Updated `get_pipeline_summary()` and `get_sales_hub_revenue_metrics()` in [service.py](file:///c:/Users/kavav/OneDrive/Desktop/REVY/Revy_Portal/backend/app/crm/service.py) to quantize SQL sums using `Decimal` and `ROUND_HALF_UP`.
5. **Automated Test & Build Verification:**
   - Added 4 dedicated security hardening tests in [test_phase4_wp40_security_hardening.py](file:///c:/Users/kavav/OneDrive/Desktop/REVY/Revy_Portal/backend/tests/test_phase4_wp40_security_hardening.py).
   - **Targeted Backend Suite:** `47 passed, 14 skipped, 11 warnings in 13.70s` (`14` skipped tests require live PG credentials/Docker).
   - **Full Backend Suite:** `40 failed, 301 passed, 14 skipped, 12 warnings in 100.16s` (`0` new regressions; all `40` failures match documented pre-existing causes in [PHASE3_REGRESSION_ANALYSIS.md](file:///c:/Users/kavav/OneDrive/Desktop/REVY/Revy_Portal/docs/phase3/PHASE3_REGRESSION_ANALYSIS.md): `31` Lead `'New'` / 6-stage vs 7-stage drift, `3` SQLite pollution, `3` user/role, `1` offline Neon DNS, `1` static 50-lead seed, `1` retired Phase 5A quote lifecycle test).
   - **Frontend Lint & Build:** `oxlint` passed with `0` errors (`318 warnings`, `122` files, `510ms`); `vite build` succeeded (`2036 modules transformed`, `0` errors, `7.62s`).
   - **Isolated Chrome Browser E2E:** Verified `7/7` E2E workflows (`E2E-AUTH-01`, `E2E-COMM-01..04`, `E2E-ACC-01`, `E2E-RBAC-AUDIT-01`) on Chromium `158.0.8127.91` against an isolated local stack (`TESTING=1`, SQLite) with `0` console, page, or HTTP `5xx` errors.

---

## 4. Remaining Technical Prerequisite (`BLK-01`)

Before any functional Phase 4 workstream starts or live-Neon UAT runs, the remaining open `WP-4.0` infrastructure blocker **`BLK-01`** must be closed by the **Database Owner**:

- **Current Finding:** Inspection of `backend/.env` confirms `DATABASE_URL` still connects as privileged role `neondb_owner`, and `MIGRATION_DATABASE_URL` is currently unset.
- **Required Action (Detailed in [PHASE4_DB_OWNER_HANDOVER.md](file:///c:/Users/kavav/OneDrive/Desktop/REVY/Revy_Portal/docs/phase4/PHASE4_DB_OWNER_HANDOVER.md)):**
  1. Configure `DATABASE_URL` in `backend/.env` with `revy_app_user` on Neon pooler host `ep-bold-mud-b5210bnt-pooler.c-7.us-east-2.aws.neon.tech` (`neondb`, `sslmode=require`).
  2. Configure `MIGRATION_DATABASE_URL` in `backend/.env` with `revy_migration_owner` on Neon direct endpoint `ep-bold-mud-b5210bnt.c-7.us-east-2.aws.neon.tech` (`neondb`, `sslmode=require`).
  3. Capture and confirm a **Neon PITR recovery point (`T0`)** before any database-changing operation (protecting existing `73` users, `1,326` audit logs, and active BMS records).
  4. Never transmit credentials via email or WhatsApp; use the approved secure configuration channel.
- **Post-Configuration Verification (Engineering):** Verify FastAPI startup against Neon (`SELECT current_user = 'revy_app_user'`), `GET /api/v1/health = 200`, `verify_alembic_schema() == ['f5a6b7c8d9e0']`, and execute live-Neon interactive Chrome E2E verification.

---

## 5. Business Decisions (`D-01` – `D-14`) Requiring Management Approval

> [!NOTE]
> **Verification Status:** `0` of `14` decisions have written management approval. Repository absence for `D-04`, `D-05`, and `D-08` has been verified across `.gsd/`, `docs/`, `backend/`, `frontend/`, and `git log --all` (`0` matches); **absence in the repository does not constitute N/A approval** — written confirmation is required.

### 5.1 Decision Approval Matrix (`D-01` through `D-14`)

| Decision ID | Business Requirement | Existing Implementation | Proposed Decision or Alternatives | Business Impact | Technical Impact | Dependencies | Responsible Approver | Approval Status | Approval Evidence |
|---|---|---|---|---|---|---|---|---|---|
| **D-01** | Downstream Lab, IMS, and Consultancy orders must only trigger after verified **`PO Received`** commitment; no auto-creation on Lead qualify or Quote activation (`.gsd/SPEC.md` §2.3, §3.5, §4.1). | `Opportunity.sub_status` is free-text `VARCHAR(255)` (`model.py#L191`). Quote activation does not trigger operational orders, **but** `route_opportunity_requirements()` (`service.py#L5109`) creates `ConsultingEngagement`, `SampleSubmission(status="Received")`, and `ProductTransaction(status="Pending")` at any stage without checking `PO Received`. | **Approve gate:** Enforce verified `PO Received` state + authorized verifier role before operational handoff; remove premature `SampleSubmission(status="Received")` creation from CRM. | Prevents uncontracted lab bench work, premature inventory reservation, or unapproved project delivery prior to confirmed customer commitment. | Gates `WP-4.1`, `WP-4.2`, `WP-4.3`; refactors `route_opportunity_requirements()` (`service.py#L5109-L5189`); adds negative commitment tests. | `D-02`, `D-03`, `D-07`, `P3-DEC-02` | Managing Director / Head of Sales | **Pending approval** | None in repo (`service.py#L5109` gap verified) |
| **D-02** | Segregation of duty for Consultancy: Sales creates `Draft` engagement; Director / Operations Head activates (`Draft -> Active`), assigns Lead Consultant, and governs milestones (`.gsd/SPEC.md` §4.2). | `crm_consulting_engagements` (`model.py#L533`) & `crm_milestones` (`model.py#L741`) exist; `route_opportunity_requirements()` inserts `Draft`; `create_consulting_engagement()` (`service.py#L6524`) lacks Director/Ops activation gate and lead-consultant assignment RBAC. | **Approve workflow:** Restrict `Draft -> Active` activation to Managing Director / Operations Head, add lead-consultant assignment, and enforce milestone sign-off authority. | Establishes operational accountability and workload ownership before consulting delivery begins. | Gates `WP-4.3` Consultancy UI, endpoints, RBAC policies, and milestone sign-off tests. | `D-01`, `crm_consulting_engagements`, `crm_milestones` | Managing Director / Operations Head | **Pending approval** | None in repo |
| **D-03** | Two-step Lab intake: CRM issues Lab Order requisition -> `LMS Sample Incoming`; Lab Admin confirms physical sample receipt (`SMP-xxxxx`, storage temp, condition) before bench work (`.gsd/SPEC.md` §4.3, `.gsd/ROADMAP.md` §5B). | `LMS` module is `is_active=False` (`init_modules.py#L50`). CRM `route_opportunity_requirements()` (`service.py#L5152`) and `create_sample_submission()` (`service.py#L6553`) immediately create `SampleSubmission(status="Received")`. | **Approve separation:** Split CRM Lab Order requisition from `LMS Sample Incoming`; require Lab Admin physical receipt confirmation to generate `SMP-xxxxx` and mark `Received`. | Ensures Lab never logs nonexistent samples or tests unverified specimens. | Gates `WP-4.1` LIMS intake, `LMS` module activation, and barcode concurrency sequence tests. | `D-01`, `D-06`, `crm_sample_submissions` | R&D Head / Lab Admin | **Deferred** *(Pending approval)* | None in repo |
| **D-04** | *Absent in Source Documents* (searched `.gsd/`, `docs/`, `backend/`, `frontend/`, `git log --all`). | None. | **Confirm:** Confirm `D-04` is intentionally skipped / N/A, or provide the missing business requirement. | Eliminates ambiguity in Phase 4 traceability & scope sign-off. | None if confirmed N/A; scoped cleanly if newly defined. | None | Managing Director / Technical Project Manager | **Pending approval** *(Confirm N/A)* | Repo search `2026-12-05` (`0` matches) |
| **D-05** | *Absent in Source Documents* (searched `.gsd/`, `docs/`, `backend/`, `frontend/`, `git log --all`). | None. | **Confirm:** Confirm `D-05` is intentionally skipped / N/A, or provide the missing business requirement. | Eliminates ambiguity in Phase 4 traceability & scope sign-off. | None if confirmed N/A; scoped cleanly if newly defined. | None | Managing Director / Technical Project Manager | **Pending approval** *(Confirm N/A)* | Repo search `2026-12-05` (`0` matches) |
| **D-06** | Lab 3-tier approval hierarchy (`Analyst -> Lab Supervisor -> R&D Head -> Lab Admin Dispatch`), category worksheets (`FS`, `WWT`, `BMP`, `SMA`), and sample-out / bio-disposal tracking (`.gsd/SPEC.md` §4.4, `.gsd/ROADMAP.md` §5B). | Only flat `crm_sample_tests` (`Pending`, `In-Progress`, `Completed`, `Cancelled`) and `crm_testing_charges` exist (`model.py#L639-L699`). No multi-tier sign-off, worksheets, or disposal tracking exist. | **Approve & supply schemas:** Ratify 3-tier sign-off authority and bio-disposal rules, and supply official `FS`, `WWT`, `BMP`, and `SMA` worksheet templates/fields. | Enforces laboratory QA compliance, report sign-off traceability, and regulatory sample disposal custody. | Blocks `WP-4.1` DB schema migration, worksheet UI, and immutable approval trigger tests. | `D-03`, `init_modules.py` (`LMS` roles) | R&D Head / Lab Admin | **Blocked by external dependency** | None in repo; worksheet schemas missing |
| **D-07** | Canonical `ims_products` SKU Master, MOQ validation, `crm_product_orders` PO verification, repeat orders, stock ledger, and dispatch challans (`.gsd/SPEC.md` §4.5, `.gsd/ROADMAP.md` §5C). | `IMS` module is `is_active=False` (`init_modules.py#L57`). `crm_product_transactions` (`model.py#L702`) uses free-text `product_name` and optional `sku_code`; `crm_services` holds lab services only. | **Approve & supply dataset:** Supply canonical SKU Master (SKU, name, category, UoM, MOQ, base price, GST HSN) and approve PO verification & stock deduction rules. | Prevents invalid SKUs, below-MOQ orders, negative inventory, and unverified product dispatches. | Blocks `WP-4.2` DB migration (`ims_products`, `ims_stock_movements`), `SELECT ... FOR UPDATE` reservation logic, and `IMS` UI. | `D-01`, `crm_product_transactions` | Head of Commercial / Managing Director | **Blocked by external dependency** | None in repo; canonical SKU Master missing |
| **D-08** | *Absent in Source Documents* (searched `.gsd/`, `docs/`, `backend/`, `frontend/`, `git log --all`). | None. | **Confirm:** Confirm `D-08` is intentionally skipped / N/A, or provide the missing business requirement. | Eliminates ambiguity in Phase 4 traceability & scope sign-off. | None if confirmed N/A; scoped cleanly if newly defined. | None | Managing Director / Technical Project Manager | **Pending approval** *(Confirm N/A)* | Repo search `2026-12-05` (`0` matches) |
| **D-09** | Statutory Tax Invoicing (`billing_invoices`) with consecutive tax invoice series strictly separate from CRM Proforma Invoices (`.gsd/SPEC.md` §3.3, §4.6, `.gsd/ROADMAP.md` §5D). | Only `crm_proforma_invoices` (`REVY/PI/{FY}/{0001}`) exists (`invoice_model.py#L66`), protected by `trg_pi_*` immutability triggers & `403 DIRECT_PI_MUTATION_DISABLED`. No `billing_invoices` tables exist. | **Approve written Finance policy:** Define statutory invoice series format, FY reset rules, approval authority, and credit/debit note rules while keeping `crm_proforma_invoices` untouched. | Ensures GST statutory compliance and prevents gaps or alterations in issued tax invoices. | Blocks `WP-4.4` Alembic migration, sequential numbering lock tests, and immutable invoice triggers. | `D-10`, `P3-DEC-06` (`trg_pi_*`) | CFO / Finance Manager | **Blocked by external dependency** | None in repo; written Finance spec missing |
| **D-10** | Taxation (HSN/SAC GST rules), payment receipts, and bank UTR reconciliation (`billing_payments`, `billing_payment_allocations`) (`.gsd/SPEC.md` §4.6, `.gsd/ROADMAP.md` §5D). | `crm_tax_configurations` / `crm_tax_rates` and `FinancialCalculator` (`financial_service.py`) support PI GST (`INTRA_STATE`, `INTER_STATE`, `EXEMPT`, GSTIN validation). No `billing_payments`, UTR matching, or SKU-level HSN/SAC mapping exists. | **Approve written Finance rules:** Define HSN/SAC tax rates per service/SKU, TDS/partial-payment rules, UTR reconciliation workflow, and accounting exports. | Guarantees exact tax computation, audit-proof payment allocation, and prevention of over-allocation. | Blocks `WP-4.4` Payments & UTR allocation tables, `Decimal` tests, and Finance UI. | `D-09`, `FinancialCalculator` | CFO / Finance Manager | **Blocked by external dependency** | None in repo; Finance rules missing |
| **D-11** | Sales Funnel Stage Definition: `.gsd/SPEC.md` §3.1 lists 6 stages (`Enquiry -> Qualify -> Develop -> Propose/Offer -> Negotiate -> Close`) with `Won` locked to `Close` and manual progression. | Codebase (`model.py#L169`, `schema.py#L1705`, `service.py#L4497`, `CrmOpportunitiesPage.jsx#L29`) runs a **7-stage automated funnel** (`Enquiry`, `Offer`, `Negotiation`, `PI Issued`, `Supply`, `Payment`, `Dormant`, enforced by `ck_crm_opportunities_stage`), allows `Won` at any stage, while `OpportunityDetailModal.jsx#L32` shows stale 6-stage labels. | **Option A (Recommended by Implementation Footprint):** Ratify live 7-stage event-driven funnel, clean stale UI modal/docs, confirm `Won` stage precondition, and align `31` legacy tests. **Option B:** Revert schema/service/Kanban to 6-stage manual funnel. | Determines exact sales KPI stages, Kanban columns, and commercial conversion reporting across leadership dashboards. | Governs `WP-4.0` test remediation (`31` failing legacy tests), Kanban/modal UI cleanup, and `byStage` analytics. | `D-14`, `P4-OPS-04` | Managing Director / Head of Sales | **Pending approval** | Live 7-stage vs `.gsd/SPEC.md` 6-stage delta verified |
| **D-12** | Quotation Management: `.gsd/SPEC.md` §3.2 (`D-12.1..D-12.5`) defines `FileMetadata` uploads, `Draft -> Internal Review -> Shared with Client -> Accepted -> Superseded -> Rejected`, Manager pre-share approval, and sending evidence. | Phase 3 (`P3-DEC-01..07`, `commercial_service.py`) runs `Draft -> Activated -> Deactivated` (`ck_opp_quote_status_valid`), line-item builder + atomic PI issuance (`403 ROUTE_RETIRED` on `/submit`, `/approve`, `/share`, `/revise`). Dead legacy methods remain in `service.py#L5632-L6191`; `sent_*` columns exist on `model.py#L849`. | **Ratify `P3-DEC-01..07` baseline** (line-item builder + atomic PI) and decide whether **Manager pre-activation approval (`D-12.2`)** and/or **client sending evidence logging (`D-12.5`)** must be added in Phase 4. | Clarifies whether sales reps can continue directly issuing quotes/PIs or require manager sign-off and tracked client dispatch proof first. | Governs cleanup of dead methods (`service.py#L5632-L6191`), `1` retired test, and whether Phase 4 needs additive approval/dispatch migrations & triggers. | `P3-DEC-01..07`, `trg_quotation_*`, `trg_pi_*` | Head of Sales / CRM Administrator / Managing Director | **Pending approval** | Shipped Phase 3 code vs `.gsd/SPEC.md` verified |
| **D-13** | Revenue Reporting & Historical Snapshots: Currency-grouped `Open`, `Won`, `Lost` metrics (`estimated_value` + `currency`), FX conversion policy if any, and historical snapshots (`.gsd/SPEC.md` §3.4). | `get_sales_hub_revenue_metrics()` (`service.py#L5563`) & `get_pipeline_summary()` (`service.py#L4401`) group by `Opportunity.currency` over `estimated_value` with `labelingNotice` (JSON response casts values to `float()` after `Decimal` sum quantization). No FX conversion or historical snapshot tables exist. | **Approve reporting rules:** Select valuation basis (`estimated_value` vs activated PI vs billed), FX policy (strictly currency-grouped without mixing vs approved FX rate table), snapshot frequency/retention, and role visibility. | Protects executive financial reporting from silent FX mixing errors and establishes reliable historical pipeline trend audits. | Blocks `WP-4.5` snapshot schema, scheduled capture job, FX rules, and `Decimal` JSON serialization policy. | `D-11`, `D-14`, `crm_currencies` | CFO / Finance Manager / Head of Sales | **Pending approval** | Live `service.py` verified; snapshot engine absent |
| **D-14** | Opportunity Closure & Reopening: `Won` requires `Close` stage; mandatory `loss_reason` on `Lost`; `CRM_ADMIN` or `CRM_SALES_MANAGER` may reopen with mandatory reason + audit; define snapshot restatement impact (`.gsd/SPEC.md` §3.1). | `service.py` requires `lossReason` (`L4536`) & `wonReason` (`L4546`), allows `Won` at any stage. `reopen_opportunity()` (`L5468`) requires reason + audit, **excludes `CRM_SALES_MANAGER`** (`L5481`), and **rejects `reopenStage="PI Issued"`** (`L5517`) while `schema.py#L1772` accepts `"PI Issued"`. | **Approve governance rules:** Align `PI Issued` reopen validation (`BLK-04`), decide whether `CRM_SALES_MANAGER` may reopen or only `CRM_ADMIN`, define reopen count/time limits, and choose closed-period snapshot handling (prospective adjustment vs restatement). | Prevents unauthorized reversal of closed deals and ensures historical revenue reports remain trustworthy if a closed deal is reopened. | Fixes `schema.py#L1772` vs `service.py#L5517` bug (`BLK-04`), updates reopen RBAC (`service.py#L5481`), and gates `WP-4.5` snapshot restatement logic. | `D-11`, `D-13` | Managing Director / Head of Sales / CFO | **Pending approval** | `schema.py#L1772` vs `service.py#L5517` defect verified |

---

### 5.2 Business-Friendly Highlights of Critical Decisions

#### D-01 — `PO Received` Commitment Gate *(Controlling Operational Start)*
- **What is happening today:** CRM allows quotations to be activated safely without creating lab/stock work, **except** an existing endpoint (`route-requirements`) currently creates Consulting Drafts, Lab `SampleSubmission` records immediately labeled `Received`, and pending Product Transactions at any stage without checking whether a Purchase Order has been received.
- **Decision needed:** Management needs to confirm **when** an opportunity becomes a binding operational commitment (`PO Received` sub-status/milestone with PO verification) and **who** (e.g., Sales Manager, Commercial Ops, or Finance) has authority to verify `PO Received`, plus confirm that CRM must **never** create `Received` lab samples directly — only a Lab Admin can confirm physical sample arrival (`D-03`).

#### D-02 — Consultancy Activation & Consultant Assignment *(Separating Sales from Delivery)*
- **What is happening today:** The database already contains placeholder tables for Consulting Engagements and Milestones, and CRM can insert a `Draft` record, but there is no approval workflow separating a commercial `Draft` created by Sales from an `Active` billable engagement approved by Operations leadership.
- **Decision needed:** Confirm that Sales only initiates a `Draft` after `PO Received`, while **Managing Director or Operations Head** must approve `Draft -> Active`, assign the **Lead Consultant**, and govern **Milestone completion sign-offs**.

#### D-11 — Sales Funnel Structure *(Live 7-Stage vs. Spec 6-Stage)*
- **What is happening today:** The original design spec described a 6-stage manual pipeline (`Enquiry -> Qualify -> Develop -> Propose/Offer -> Negotiate -> Close`). However, the application built and running in Phase 3 uses a **7-stage automated event-driven pipeline** (`Enquiry -> Offer -> Negotiation -> PI Issued -> Supply -> Payment`, plus `Dormant`), with one stale UI modal still displaying the old 6 stage labels and `31` legacy automated tests failing because they expect the old stages.
- **Decision needed:** Leadership must formally choose **Option A (Keep the live 7-stage automated funnel and update UI labels/tests to match)** or **Option B (Migrate database, backend, and Kanban board back to the 6-stage manual funnel)**, and decide whether **`Won`** may happen at any stage or only at an approved closing stage (`Negotiation`/`PI Issued`/`Payment` or `Close`).

#### D-12 — Quotation Lifecycle & Manager Pre-Approval *(Phase 3 Baseline vs. Added Controls)*
- **What is happening today:** Phase 3 replaced legacy PDF-upload/multi-step quotation approvals with a structured **line-item Quotation builder** (`Draft -> Activated -> Deactivated`) tied atomically to immutable Proforma Invoice generation (`403 ROUTE_RETIRED` on legacy `/submit`, `/approve`, `/share`, `/revise`). Currently, any authorized Sales user can activate a quotation directly, and old retired quotation code remains unused in `service.py`.
- **Decision needed:** Confirm whether **Phase 3's streamlined line-item Quotation + PI flow remains the approved commercial process**, and specify whether Phase 4 must add (a) **Manager approval prior to Activation/PI issuance** (`D-12.2`) and/or (b) **Client Dispatch / Sending Evidence capture** (`D-12.5`) using existing database timestamp/recipient columns.

#### D-13 — Revenue Reporting Basis, Multi-Currency FX & Historical Snapshots
- **What is happening today:** Sales Hub and Pipeline Summary currently total Opportunity `estimated_value` grouped strictly by currency (`INR`, `USD`, etc.) with a labeling notice — no cross-currency totals are summed, no FX conversion rate exists, and no historical month-end/week-end revenue snapshot engine exists.
- **Decision needed:** CFO and Head of Sales must approve: (1) **Which figure represents pipeline/won revenue** (`Opportunity.estimated_value` vs. Activated Quotation/PI total vs. Statutory Tax Invoice total); (2) **FX rule** (keep strictly separated by currency, or convert to INR using a specified CFO-approved rate table); (3) **Snapshot cadence & retention** (daily/weekly/monthly lock); and (4) **Access permissions** for financial trend views.

#### D-14 — Opportunity Closure, Reopening Authority & Closed-Period Restatement
- **What is happening today:** The codebase requires both a `wonReason` and `lossReason`, currently lets any stage be marked `Won`, restricts **Reopening** strictly to `CRM_ADMIN` (blocking `CRM_SALES_MANAGER` even though `.gsd/SPEC.md` included `CRM_SALES_MANAGER`), and has a code bug where the API input schema accepts `reopenStage="PI Issued"` (`schema.py#L1772`) but the service rejects it (`service.py#L5517`).
- **Decision needed:** Management & CFO must approve: (1) fixing `reopenStage="PI Issued"` validation; (2) whether **`CRM_SALES_MANAGER`** should be permitted to reopen closed deals alongside `CRM_ADMIN`, or stay `CRM_ADMIN`-only; (3) any reopen count/time window limits; and (4) **Financial Snapshot Impact** — if a closed deal from a prior locked period is reopened, whether historical period snapshots remain immutable (recording the variance in the current open period) or get restated with an audit trail.

#### Summary of Operational & Compliance Decisions (`D-03` – `D-10`)
- **`D-04`, `D-05`, `D-08` (Missing Source IDs):** Not found anywhere in documentation or code. Managing Director / Technical Project Manager must sign off whether these IDs are **N/A** or supply requirements.
- **`D-03` & `D-06` (LIMS Intake, 3-Tier Approvals & Worksheets):** R&D Head and Lab Admin must confirm two-step intake isolation (`CRM Lab Order -> LMS Sample Incoming -> Physical Receipt`), 3-tier release authority (`Analyst -> Supervisor -> R&D Head -> Lab Admin Dispatch`), bio-disposal custody rules, and provide `FS`/`WWT`/`BMP`/`SMA` worksheet schemas (`WP-4.1` blocker).
- **`D-07` (IMS Product Master & MOQ):** Head of Commercial and MD must supply the canonical `ims_products` dataset and confirm MOQ, customer PO verification, and stock reservation policies (`WP-4.2` blocker).
- **`D-09` & `D-10` (Statutory Billing, GST & UTR Payments):** CFO / Finance Manager must supply written statutory GST tax invoice series policies, HSN/SAC tax structures, TDS/partial payment handling, and UTR bank reconciliation rules (`WP-4.4` blocker).

---

## 6. External Datasets & Specifications Required Before Implementation

The following external business artifacts are **not present in the repository** and are hard prerequisites for their respective work packages:

| Artifact ID | Required Dataset / Specification | Target Work Package & Decision | Responsible Owner | Current Status | Required Minimum Fields / Contents |
|---|---|---|---|---|---|
| **`EXT-01`** | **Permanent Neon `.env` Credentials & `T0` PITR Confirmation** | `WP-4.0` (`BLK-01`) | Database Owner | **Missing (`backend/.env` still uses `neondb_owner`)** | `DATABASE_URL` (`revy_app_user` on pooler), `MIGRATION_DATABASE_URL` (`revy_migration_owner` on direct endpoint), confirmed Neon PITR timestamp `T0`. |
| **`EXT-02`** | **Canonical Product SKU Master & MOQ Dataset** | `WP-4.2` (`D-07`) | Head of Commercial / MD | **Missing** | Official SKU code, product name, category, Unit of Measure (UoM), Minimum Order Quantity (MOQ), base price, GST HSN code, active/repeat-order eligibility rules. |
| **`EXT-03`** | **Written Finance Policy: Statutory Tax Invoicing & Series (`D-09`)** | `WP-4.4` (`D-09`) | CFO / Finance Manager | **Missing** | Statutory invoice numbering format & FY reset rule, Proforma-to-Tax-Invoice link rule, approval gate before issue, credit/debit note rules, cancellation/voiding policy. |
| **`EXT-04`** | **Written Finance Rules: GST HSN/SAC, Receipts & UTR Reconciliation (`D-10`)** | `WP-4.4` (`D-10`) | CFO / Finance Manager | **Missing** | HSN/SAC codes by product/service, CGST/SGST/IGST/exempt applicability, TDS/advance/partial-payment rules, UTR verification fields, accounting export format. |
| **`EXT-05`** | **Laboratory Bench Worksheet Templates (`FS`, `WWT`, `BMP`, `SMA`) & Custody Policy** | `WP-4.1` (`D-03`, `D-06`) | R&D Head / Lab Admin | **Missing** | Parameter lists, calculation formulas, pass/fail limits, required attachments for FS/WWT/BMP/SMA, barcode label fields (`SMP-xxxxx`), bio-disposal sign-off rules. |
| **`EXT-06`** | **Interactive E2E Debugging Channel Decision *(Optional for Live-Neon Browser QA)*** | `WP-4.0` (`BLK-02`) | QA Lead / Environment Owner | **Deferred / Isolated Local Passed** | Confirmation to enable Chrome `DevToolsActivePort` against staging/Neon or authorize headless Playwright for automated CI browser E2E. |

---

## 7. Work Package Authorization Request (`WP-4.0` – `WP-4.5`)

Each work package is presented below for **independent authorization** once its specific prerequisites are met:

| Work Package | Scope Summary | Required Business Approvals | Required External Dependencies | Technical Dependencies | Key Deliverables | Acceptance Criteria | Eligible for Independent Authorization? |
|---|---|---|---|---|---|---|---|
| **`WP-4.0`**<br>Technical Foundation & Phase 3 Closure | Complete `.env` least-privilege DB switch, Neon runtime boot verification, `T0` capture, live-Neon browser E2E, and post-decision cleanup (`PI Issued` reopen, dead Phase 5A code, `40` legacy tests). | **Part A (Tech/Sec/DB):** None.<br>**Part B (Code/Test cleanup):** `D-11`, `D-12`, `D-14`. | **`EXT-01`** (`backend/.env` DB Owner update + `T0` PITR). Optional `EXT-06`. | Live Neon connectivity as `revy_app_user`; Neon `f5a6b7c8d9e0` schema parity. | Completed: fail-closed prod guards, storage traversal guard, Azure fail-closed, signature MIME+ext, `Decimal` sums.<br>Pending: Neon runtime boot & `P4-OPS-04` cleanup. | `SELECT current_user = 'revy_app_user'`; `GET /api/v1/health = 200`; `verify_alembic_schema() = ['f5a6b7c8d9e0']`; live-Neon E2E passing; clean post-decision suite. | **Yes** *(Technical runtime closure eligible immediately upon `EXT-01`; legacy code/test reconciliation gated on `D-11`/`D-12`/`D-14`)* |
| **`WP-4.1`**<br>Phase 5B: Laboratory & LIMS Commercial Handoff | Enable `LMS` module; two-step CRM Lab Order -> `LMS Sample Incoming` -> Lab Admin receipt (`SMP-xxxxx`); FS/WWT/BMP/SMA worksheets; 3-tier approval + bio-disposal. | `D-01`, `D-03`, `D-06`. | **`EXT-05`** (Worksheet schemas & bio-disposal SOP) + `T0` PITR before migration. | `WP-4.0` complete; Alembic migration off `f5a6b7c8d9e0` (`revy_migration_owner`); `LMS` RBAC & `revy_app_user` grants. | Normalized LIMS tables, `LMS` backend router/service/permissions, `LMS` UI queues/worksheets/approvals, barcode & RBAC tests. | `LMS` role isolation proven (CRM blocked from physical receipt); 3-tier approvals append-only; concurrency-safe `SMP-xxxxx` generation; clean PG/lint/build/E2E. | **Yes** *(Independent of `WP-4.2`, `WP-4.3`, `WP-4.4`, `WP-4.5` once `D-01`, `D-03`, `D-06`, `EXT-05`, and `WP-4.0` DB closure complete)* |
| **`WP-4.2`**<br>Phase 5C: Product Orders & Inventory Management (IMS) | Enable `IMS` module; canonical `ims_products` master; MOQ validation; `crm_product_orders` PO verification; repeat orders; stock ledger & dispatch challan. | `D-01`, `D-07`. | **`EXT-02`** (Canonical SKU Master & MOQ CSV/Excel dataset) + `T0` PITR. | `WP-4.0` complete; Alembic migration off `f5a6b7c8d9e0`; concurrency lock (`SELECT ... FOR UPDATE`) & `revy_app_user` grants. | `ims_products`, `crm_product_orders`, `ims_stock_movements` + append-only triggers; IMS service/router/UI; MOQ & concurrency barrier tests. | Zero free-text SKU bypass; below-MOQ orders rejected; concurrent reservations never go negative; clean PG/lint/build/E2E. | **Yes** *(Independent of `WP-4.1`, `WP-4.3`, `WP-4.4`, `WP-4.5` once `D-01`, `D-07`, `EXT-02`, and `WP-4.0` complete)* |
| **`WP-4.3`**<br>Consultancy Activation & Milestones | Enforce verified `PO Received` gating on operational routing; Director / Ops Head `Draft -> Active` activation, lead-consultant assignment, and milestone sign-off controls. | `D-01`, `D-02`. | **None** *(Beyond `EXT-01` DB credentials; `T0` PITR if migration added)*. | `WP-4.0` complete; refactor `route_opportunity_requirements()` (`service.py#L5109`); extend `crm_consulting_engagements` & `crm_milestones` if extra columns needed. | `PO Received` routing gate; Consultancy activation/assignment API + UI + RBAC; negative gate & milestone tests. | Sales blocked from activating Consultancy or routing pre-PO; Director/Ops Head activation & milestone tracking verified in PG & browser E2E. | **Yes — Highest Independence** *(Smallest dependency set; zero external spreadsheets required once `D-01` & `D-02` are approved)* |
| **`WP-4.4`**<br>Phase 5D: Statutory Billing, GST & UTR Payments | Isolated statutory GST tax invoicing (`billing_invoices`, `billing_invoice_items`), consecutive series, HSN/SAC GST, payment receipts (`billing_payments`), and UTR reconciliation. | `D-09`, `D-10`. | **`EXT-03`** & **`EXT-04`** (Written Finance specifications) + `T0` PITR. | `WP-4.0` complete; Alembic migration off `f5a6b7c8d9e0`; strict isolation preserving `crm_proforma_invoices` & `trg_pi_*`. | Dedicated `BILLING` module/service/router/UI; consecutive invoice locking; `Decimal` tax & allocation engine; immutable triggers. | Consecutive numbering under concurrency (`Barrier` tests); zero over-allocation; `crm_proforma_invoices` (`trg_pi_*`) completely untouched; clean E2E. | **Yes** *(Independent of `WP-4.1`, `WP-4.2`, `WP-4.3` once `D-09`, `D-10`, `EXT-03`, `EXT-04`, and `WP-4.0` complete)* |
| **`WP-4.5`**<br>Historical Revenue Snapshots & Hardening | Implement approved historical snapshot tables/scheduler, multi-currency FX reporting rules, closure/reopen restatement rules, `D-11`/`D-12`/`D-14` full alignment, and final release gate. | `D-11`, `D-12`, `D-13`, `D-14`. | **None** *(Policy decisions only, plus `T0` PITR before migration)*. | `WP-4.0` complete; schema/service alignment (`PI Issued`, reopen RBAC, stage model); snapshot migration. | Snapshot tables/scheduler; executive multi-currency analytics UI; closed-period restatement logic; full regression + E2E release gate. | Zero silent cross-currency sums; snapshots immutable per period lock; all approved closure/reopen rules enforced; full release suite passing. | **Yes** *(Code cleanup subset can run right after `D-11`/`D-12`/`D-14`; snapshot build runs independently or as final cross-module hardening)* |

---

## 8. Expected Implementation Sequence & Evaluation of First Eligible Work Package

### 8.1 Recommended Execution Sequence

```
Step 0 [Immediate Technical Closure]:
  WP-4.0 Part A (Database Owner configures backend/.env + PITR T0 -> Engineering verifies live Neon FastAPI boot & live-Neon E2E)
       │
       ├──► Track A (Fastest Functional Start — Operations / Sales):
       │      Approve D-01, D-02  ──►  WP-4.3 (Consultancy Activation & PO Gate)
       │
       ├──► Track B (Sales Governance & Reporting Foundation):
       │      Approve D-11, D-12, D-13, D-14 (+ D-04/D-05/D-08 N/A)
       │         ├─► WP-4.0 Part B (Fix PI Issued mismatch, reopen RBAC, stale UI labels, 40 legacy tests)
       │         └─► WP-4.5 (Historical Revenue Snapshots & Hardening)
       │
       ├──► Track C (Once R&D / Lab Worksheets Delivered):
       │      Approve D-01, D-03, D-06 + Supply EXT-05  ──►  WP-4.1 (LIMS)
       │
       ├──► Track D (Once Commercial SKU Master Delivered):
       │      Approve D-01, D-07 + Supply EXT-02  ──►  WP-4.2 (Product Orders & IMS)
       │
       └──► Track E (Once CFO Finance Specs Delivered):
              Approve D-09, D-10 + Supply EXT-03, EXT-04  ──►  WP-4.4 (Statutory Billing & UTR)
```

### 8.2 Comparison: `WP-4.3` vs. `WP-4.5` as the First Eligible Functional Work Package

Because `WP-4.1` (LIMS), `WP-4.2` (IMS), and `WP-4.4` (Statutory Billing) all depend on major external datasets or written Finance/Lab specifications (`EXT-02`, `EXT-03`, `EXT-04`, `EXT-05`), **`WP-4.3` and `WP-4.5` are the only two functional packages that do not wait on external Excel datasets or departmental SOP packages** (once business decisions are signed):

| Evaluation Criterion | `WP-4.3` — Consultancy Activation & Milestones | `WP-4.5` — Historical Revenue Snapshots & Hardening |
|---|---|---|
| **Approval Footprint** | **Smallest (`2` decisions):** `D-01` + `D-02`. | **Larger (`4` decisions):** `D-11` + `D-12` + `D-13` + `D-14`. |
| **External Datasets Required** | **None.** | **None** *(but requires explicit CFO policy on FX & period restatement)*. |
| **Existing Schema Readiness** | Anchor tables (`crm_consulting_engagements`, `crm_milestones`) already exist at `f5a6b7c8d9e0`. | Snapshot tables do not exist yet; requires new Alembic migration + scheduler design. |
| **Scope & Risk Isolation** | **High isolation:** Scoped cleanly to PO gating (`route_opportunity_requirements`) and Consultancy activation/milestones; low regression risk on existing Phase 3 commercial tests. | **Broad cross-cutting touch:** Touches Opportunity stages/Kanban, Quotation deprecation (`service.py#L5632-L6191`), Reopen RBAC, Revenue APIs, and `32`+ failing legacy tests (`D-11`/`D-12`). |
| **Strategic Sequencing Value** | Fastest end-to-end Phase 4 functional delivery (`PO Received -> Director Activation -> Delivery Milestones`) and immediately closes the un-gated `route_opportunity_requirements()` vulnerability (`D-01`). | Early resolution of `D-11`/`D-12`/`D-14` unblocks **`WP-4.0 Part B`** (cleaning up code divergences & turning the full backend suite green), while full snapshot reporting (`WP-4.5`) also doubles cleanly as the Phase 4 capstone once other operational states stabilize. |

**Recommendation:**
1. Authorize **`WP-4.3` (Consultancy Activation & PO Commitment Gate)** as the **first functional implementation package** once `D-01`, `D-02`, and `WP-4.0` DB credentials (`BLK-01`) are closed — it carries the fewest dependencies, closes an active pre-PO routing gap (`service.py#L5109`), and delivers value fastest without waiting on external datasets.
2. **In parallel**, obtain MD/Sales/CFO decisions on **`D-11`, `D-12`, `D-14`, and `D-04`/`D-05`/`D-08`** so engineering can execute **`WP-4.0` legacy code/test reconciliation** immediately (`PI Issued` fix, stale UI cleanup, `40`-test triage), and authorize **`WP-4.5`** either concurrently (if `D-13` FX/snapshot rules are approved early) or as the final hardening & snapshot capstone.

---

## 9. Risks of Proceeding Without Formal Decisions & Prerequisites

| Risk ID | Risk if Implementation Starts Unapproved | Affected Area | Potential Severity | Mitigation |
|---|---|---|---|---|
| **`RSK-P4-01`** | **Building Wrong Sales Funnel or Quotation Flow (`D-11`, `D-12`):** Implementing cleanup or downstream stage triggers assuming 6-stage vs. 7-stage or direct-vs-approved quotes could force rework of database constraints, UI Kanban boards, and `31`+ automated tests. | Opportunity UI, DB `CHECK` constraints, Sales team workflows, test suite. | **High** | Freeze funnel/quotation changes (`WP-4.0 Part B` & `WP-4.5`) until `D-11` & `D-12` are signed. |
| **`RSK-P4-02`** | **Premature Operational Triggering (`D-01`, `D-02`, `D-03`):** Leaving `route_opportunity_requirements()` un-gated risks generating `SampleSubmission(status="Received")` or delivery records before a genuine customer Purchase Order exists, corrupting lab/delivery queues. | CRM-to-Ops handoff, LIMS intake, Consultancy engagements. | **High** | Enforce `D-01` `PO Received` verification gate prior to activating `WP-4.1`–`WP-4.3`. |
| **`RSK-P4-03`** | **Financial Misstatement & Statutory Non-Compliance (`D-09`, `D-10`, `D-13`, `D-14`):** Guessing GST HSN/SAC rules, consecutive tax series, FX rates, or closed-period restatement rules risks non-compliant GST invoices, broken UTR audits, and inaccurate management revenue figures. | Statutory Billing (`WP-4.4`), Executive Dashboards (`WP-4.5`), Audits. | **Critical** | Prohibit any billing/tax/FX/snapshot coding until CFO supplies written policies (`EXT-03`, `EXT-04`, `D-13`, `D-14`). |
| **`RSK-P4-04`** | **Inventory & Lab Rework from Missing Master Data (`D-06`, `D-07`):** Creating placeholder SKU tables or guessed lab worksheets without official commercial MOQs and R&D parameter templates leads to post-launch data migration failures and user rejection. | `WP-4.1` (LIMS), `WP-4.2` (IMS). | **High** | Require `EXT-02` SKU Master and `EXT-05` Worksheet Schemas before starting `WP-4.1` / `WP-4.2` migrations. |
| **`RSK-P4-05`** | **Unrecoverable Data / Privilege Drift in Shared Neon (`BLK-01`):** Running the app or tests using `neondb_owner` bypasses `revy_app_user` least-privilege RLS/ACL checks and risks corrupting the `73` active users / `1,326` audit logs / BMS data without a `T0` PITR bookmark. | Neon PostgreSQL `18.7`, live BMS records, Phase 3 immutability triggers. | **Critical** | Hold all runtime verification & future migrations until Database Owner configures `backend/.env` and confirms `T0` (`PHASE4_DB_OWNER_HANDOVER.md`). |

---

## 10. Formal Approval, Scope Selections & Remarks

Please complete the applicable sections below, record any scope remarks or dataset attachment references, and return signed authorization before engineering unlocks downstream work packages.

### 10.1 Decision Sign-Off Checklist *(To Be Completed by Approvers)*

- **`D-01` (`PO Received` Gate):** `[ ] Approved` `[ ] Approved w/ Changes` `[ ] Deferred` — Authorized `PO Received` verifier role(s): `____________________`
- **`D-02` (Consultancy Activation & Lead Consultant):** `[ ] Approved` `[ ] Approved w/ Changes` `[ ] Deferred` — Remarks: `____________________`
- **`D-03` (Lab Two-Step Intake & Physical Receipt):** `[ ] Approved` `[ ] Remains Deferred` `[ ] Rejected` — Target phase: `____________________`
- **`D-04`, `D-05`, `D-08` (Unmapped Decision IDs):** `[ ] Confirmed N/A (Skipped)` `[ ] Specifications Attached Below`
- **`D-06` (LIMS 3-Tier Approvals & FS/WWT/BMP/SMA Worksheets):** `[ ] Approved w/ Templates Attached (EXT-05)` `[ ] Deferred`
- **`D-07` (IMS SKU Master, MOQ & PO Verification):** `[ ] Approved w/ SKU Master Attached (EXT-02)` `[ ] Deferred`
- **`D-09` (Statutory Tax Invoice Series & Rules):** `[ ] Approved w/ Finance Spec Attached (EXT-03)` `[ ] Deferred`
- **`D-10` (HSN/SAC GST, Payments & UTR Rules):** `[ ] Approved w/ Finance Spec Attached (EXT-04)` `[ ] Deferred`
- **`D-11` (Sales Funnel Stages & `Won` Stage Rule):** `[ ] Option A (Ratify Live 7-Stage)` `[ ] Option B (Migrate to 6-Stage)` — Allowed `Won` stage(s): `____________________`
- **`D-12` (Quotation Baseline vs. Approval/Send Proof):** `[ ] Ratify P3-DEC-01..07 Only` `[ ] Add Manager Pre-Approval (D-12.2)` `[ ] Add Client Send Proof (D-12.5)`
- **`D-13` (Revenue Valuation Basis, FX & Snapshot Cadence):** Valuation basis: `__________` | FX policy: `__________` | Cadence: `__________`
- **`D-14` (Reopening Role Authority, Limits & Restatement):** Allow `CRM_SALES_MANAGER` reopen? `[ ] Yes` `[ ] No (CRM_ADMIN Only)` | Fix `PI Issued` bug: `[ ] Yes` | Closed-period restatement rule: `____________________`

### 10.2 Work Package Authorization Selection

- `[ ]` **`WP-4.0 Part A`** — Neon `.env` & PITR `T0` Closure *(Authorized via Database Owner handover)*
- `[ ]` **`WP-4.0 Part B`** — Legacy Code & `40`-Test Reconciliation *(Requires `D-11`, `D-12`, `D-14`)*
- `[ ]` **`WP-4.3`** — Consultancy Activation & Milestones *(Requires `D-01`, `D-02` + `WP-4.0`)*
- `[ ]` **`WP-4.5`** — Historical Revenue Snapshots & Hardening *(Requires `D-11`–`D-14` + `WP-4.0`)*
- `[ ]` **`WP-4.1`** — LIMS Commercial Handoff & Bench Workflows *(Requires `D-01`, `D-03`, `D-06`, `EXT-05` + `WP-4.0`)*
- `[ ]` **`WP-4.2`** — Product Orders & IMS *(Requires `D-01`, `D-07`, `EXT-02` + `WP-4.0`)*
- `[ ]` **`WP-4.4`** — Statutory Billing, GST & UTR Payments *(Requires `D-09`, `D-10`, `EXT-03`, `EXT-04` + `WP-4.0`)*

### 10.3 Sign-Off & Remarks Blocks

| Role | Stakeholder / Approver Name | Decisions & Packages Owned | Approval Decision | Signature / Date | Remarks / Attached Files |
|---|---|---|---|---|---|
| **Managing Director** | | `D-01`, `D-02`, `D-04`, `D-05`, `D-07`, `D-08`, `D-11`, `D-12`, `D-14` & Overall Phase 4 Go/No-Go | | | |
| **Head of Sales** | | `D-01`, `D-11`, `D-12`, `D-13`, `D-14`, `WP-4.0 Part B`, `WP-4.3`, `WP-4.5` | | | |
| **Operations Head** | | `D-02`, `WP-4.3` | | | |
| **CFO / Finance Manager** | | `D-09`, `D-10`, `D-13`, `D-14`, `EXT-03`, `EXT-04`, `WP-4.4`, `WP-4.5` | | | |
| **R&D Head / Lab Admin** | | `D-03`, `D-06`, `EXT-05`, `WP-4.1` | | | |
| **Head of Commercial** | | `D-07`, `EXT-02`, `WP-4.2` | | | |
| **Database Owner** | | `EXT-01` (`backend/.env` credentials + Neon PITR `T0`), `WP-4.0` | | | |
