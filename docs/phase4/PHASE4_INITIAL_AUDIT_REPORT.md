# REVY Portal — Phase 4 Initial Repository & Governance Audit Report

**Audit Date:** 2026-12-05  
**Repository Branch / Commit Baseline:** `master` (`61739dc` + uncommitted Phase 3/WP-4.0 working tree)  
**Verified Alembic Head:** `f5a6b7c8d9e0` (`0` branches; `71` ORM/schema tables)  
**Overall Phase 4 Audit Verdict:** **`PHASE4_BLOCKED_PENDING_BUSINESS_APPROVAL`** *(and open `WP-4.0` credential/recovery blocker `BLK-01`)*  

---

## 1. Current Repository State

- **Git Branch & Commit Baseline:** `master`, HEAD `61739dc` (`Quatation and Invoive - Phase 3 Implemented`).
- **Protected & Uncommitted Files Preserved:**
  - `backend/.env` untouched (never overwritten or printed).
  - Protected files ([proforma_invoice.html](file:///c:/Users/kavav/OneDrive/Desktop/REVY/Revy_Portal/backend/app/templates/proforma_invoice.html), [CrmAccountsPage.jsx](file:///c:/Users/kavav/OneDrive/Desktop/REVY/Revy_Portal/frontend/src/pages/CrmAccountsPage.jsx)) untouched.
  - All `25+` modified tracked files and untracked Phase 3/4 artifacts (`f5a6b7c8d9e0`, `test_pg_phase3_full_security_and_lifecycle.py`, `test_phase4_wp40_security_hardening.py`, `docs/phase3/`, `docs/phase4/`) preserved intact.

---

## 2. Existing Implementation *(Directly Verified in Source)*

- **Authentication, Core RBAC & Runtime Isolation:**
  - JWT (`HS256`, `bcrypt` password hashing), `force_password_change` enforcement, and DB-backed `roles`, `permissions`, `modules`, `module_roles`, and `user_module_memberships` ([security.py](file:///c:/Users/kavav/OneDrive/Desktop/REVY/Revy_Portal/backend/app/core/security.py), [dependencies.py](file:///c:/Users/kavav/OneDrive/Desktop/REVY/Revy_Portal/backend/app/core/dependencies.py), [init_roles.py](file:///c:/Users/kavav/OneDrive/Desktop/REVY/Revy_Portal/backend/app/core/init_roles.py), [init_modules.py](file:///c:/Users/kavav/OneDrive/Desktop/REVY/Revy_Portal/backend/app/core/init_modules.py)).
  - `Settings.validate_production_security()` fail-closed guard ([config.py#L79-L113](file:///c:/Users/kavav/OneDrive/Desktop/REVY/Revy_Portal/backend/app/core/config.py#L79-L113), [main.py#L40-L44](file:///c:/Users/kavav/OneDrive/Desktop/REVY/Revy_Portal/backend/app/main.py#L40-L44)); `init_db()` fails closed on PostgreSQL; `verify_alembic_schema()` enforces exact Alembic head parity ([database.py#L72-L128](file:///c:/Users/kavav/OneDrive/Desktop/REVY/Revy_Portal/backend/app/core/database.py#L72-L128)).
- **Module Infrastructure ([modules/services_router.py](file:///c:/Users/kavav/OneDrive/Desktop/REVY/Revy_Portal/backend/app/modules/services_router.py)):**
  - Active modules (`is_active=True`): `BMS`, `CRM`, `USERS`.
  - Dormant modules (`is_active=False`): `MIS`, `LMS`, `IMS`, `LEAVE`, `DWR`, `REPORTS` (only stub `GET /{module}/status` routes exist).
- **CRM & Phase 3 Commercial Core ([crm/](file:///c:/Users/kavav/OneDrive/Desktop/REVY/Revy_Portal/backend/app/crm/)):**
  - `Account` (structured billing/shipping addresses + hierarchy check), `Contact`, `Lead`, `LeadNurturing`, 7-stage `Opportunity` (`Enquiry`, `Offer`, `Negotiation`, `PI Issued`, `Supply`, `Payment`, `Dormant`), line-item `OpportunityQuotation` (`Draft -> Activated -> Deactivated`), atomic immutable `ProformaInvoice` (`REVY/PI/{FY}/{0001}`, `trg_pi_*`), and `FinancialCalculator` (`Decimal` + `ROUND_HALF_UP`).
  - Bidirectional audit segregation (`exclude_application="CRM"` on `/api/v1/audit-logs`; `CRM_ADMIN`-only `/api/v1/crm/audit-logs`).
- **Placeholder Operational Entities ([crm/model.py#L533-L768](file:///c:/Users/kavav/OneDrive/Desktop/REVY/Revy_Portal/backend/app/crm/model.py#L533-L768)):**
  - Early tables `crm_consulting_engagements`, `crm_sample_submissions`, `crm_sample_tests`, `crm_testing_charges`, `crm_product_transactions`, and `crm_milestones` exist with basic CRUD/routing endpoints.
- **File Storage & Upload Security ([files/storage.py](file:///c:/Users/kavav/OneDrive/Desktop/REVY/Revy_Portal/backend/app/files/storage.py), [invoice_service.py#L200-L261](file:///c:/Users/kavav/OneDrive/Desktop/REVY/Revy_Portal/backend/app/crm/invoice_service.py#L200-L261)):**
  - `LocalStorageProvider._resolve_safe_path()` prevents traversal/null-bytes/symlinks; `AzureBlobStorageProvider` fails closed (`NotImplementedError`); `upload_signature_image()` sanitizes filenames and enforces strict ext + paired MIME + magic header validation (`WP-4.0` hardened).

---

## 3. Missing Implementation *(By Target Phase 4 Work Package)*

- **`WP-4.1` (LIMS):** Two-step Lab Order -> `LMS Sample Incoming` queue, Lab Admin physical intake (`SMP-xxxxx`), normalized `FS`/`WWT`/`BMP`/`SMA` bench worksheets, 3-tier sign-off state machine, and bio-disposal tracking do not exist.
- **`WP-4.2` (IMS):** `ims_products` canonical SKU Master, MOQ validation, `crm_product_orders` PO verification, stock movement ledger, and dispatch challans do not exist.
- **`WP-4.3` (Consultancy):** `PO Received` commitment verification gate, `OPERATIONS_HEAD` role / `crm.consulting.*` permissions, `lead_consultant_user_id` & activation/termination metadata/constraints, Director/Ops Head `Draft -> Active` workflow, milestone sign-off controls, and `/crm/consulting` UI do not exist (design complete in [PHASE4_WP43_TECHNICAL_DESIGN.md](file:///c:/Users/kavav/OneDrive/Desktop/REVY/Revy_Portal/docs/phase4/PHASE4_WP43_TECHNICAL_DESIGN.md)).
- **`WP-4.4` (Statutory Billing):** `billing_invoices`, `billing_invoice_items`, `billing_payments`, `billing_payment_allocations`, GST HSN/SAC automation, consecutive statutory numbering, and UTR reconciliation do not exist.
- **`WP-4.5` (Snapshots & Governance):** Historical revenue snapshot schema/scheduler, FX policy, closed-period restatement rules, and consolidated funnel/quotation/reopen alignment do not exist.

---

## 4. Existing Defects Found During Code Inspection

1. **CRITICAL (`BLK-01`) Runtime & Migration `.env` Misconfiguration:** `backend/.env` configures `DATABASE_URL` with `neondb_owner` and leaves `MIGRATION_DATABASE_URL` unset.
2. **HIGH (`D-01`) Ungated Requirement Routing (`service.py#L5109-L5189`):** `route_opportunity_requirements()` creates `ConsultingEngagement`, `SampleSubmission(status="Received")`, and `ProductTransaction(status="Pending")` on demand without checking `PO Received` or Lab Admin receipt.
3. **HIGH (`D-01`/`D-02`) Free-Text PO Spoofing & Unrestricted `Active` Consultancy Creation:** `Opportunity.sub_status` (`service.py#L4797`) is free-text writable by any editor; `create_consulting_engagement()` (`service.py#L6524, L6719`) allows direct `status="Active"` creation without RBAC/audit.
4. **MEDIUM (`BLK-04` / `D-14`) Reopen Validation & Role Divergence:** `OpportunityReopenRequest` ([schema.py#L1765-L1775](file:///c:/Users/kavav/OneDrive/Desktop/REVY/Revy_Portal/backend/app/crm/schema.py#L1765-L1775)) accepts `"PI Issued"` while `reopen_opportunity()` ([service.py#L5517](file:///c:/Users/kavav/OneDrive/Desktop/REVY/Revy_Portal/backend/app/crm/service.py#L5517)) rejects it and excludes `CRM_SALES_MANAGER` ([service.py#L5481](file:///c:/Users/kavav/OneDrive/Desktop/REVY/Revy_Portal/backend/app/crm/service.py#L5481)).
5. **MEDIUM (`BLK-05` / `D-11`) Stale UI Stage Labels & Dead Phase 5A Quotation Code:** Dead Phase 5A methods remain in `service.py#L5632-L6191`; stale 6-stage labels remain in [OpportunityDetailModal.jsx#L32](file:///c:/Users/kavav/OneDrive/Desktop/REVY/Revy_Portal/frontend/src/modules/crm/components/OpportunityDetailModal.jsx#L32) and [CrmOpportunityEditPage.jsx#L200,L214,L270](file:///c:/Users/kavav/OneDrive/Desktop/REVY/Revy_Portal/frontend/src/pages/CrmOpportunityEditPage.jsx#L200-L270).

---

## 5. Existing Test Failures *(Re-Run `2026-12-05`)*

- **Targeted `WP-4.0` & Phase 3 Suite:** `47 passed, 14 skipped, 11 warnings in 13.31s` (`RUN_PG_INTEGRATION_TESTS` unset offline).
- **Full Backend Regression Suite (`task-542`, `2026-12-05 15:24 IST`):** **`40 failed, 301 passed, 14 skipped, 12 warnings in 126.68s`** — every single failure matches [PHASE3_REGRESSION_ANALYSIS.md](file:///c:/Users/kavav/OneDrive/Desktop/REVY/Revy_Portal/docs/phase3/PHASE3_REGRESSION_ANALYSIS.md):
  - `3` persistent SQLite pollution (`test_breakfast_master_workflow.py`; pass `7/7` on clean DB)
  - `3` pre-existing user/role failures (`test_login_and_full_workflow.py`, `test_user_centric_architecture.py`, `test_role_assignment_security_and_director_analytics.py`)
  - `1` unauthorized direct Neon connection offline (`test_postgresql_qualification_without_outer_join_error`)
  - `1` static 50-lead fixture (`test_seeded_funnel_metrics_and_ratios`)
  - `31` Lead `'New'` / nurturing `'Overdue'` / 6-stage vs 7-stage Opportunity funnel drift (`D-11`)
  - `1` intentionally retired Phase 5A quote lifecycle test (`D-12`)
- **Frontend:** `oxlint` **`318 warnings, 0 errors`** (`252ms`, `122` files); `vite build` **`2036 modules transformed`, `0` errors** (`1.05s`).

---

## 6. Database and Environment Status

- **Alembic Offline Head:** `f5a6b7c8d9e0 (head)` (`0` branches).
- **Neon Environment (`backend/.env` Check `2026-12-05 15:23 IST`):** `DATABASE_URL` still connects as **`neondb_owner`**, `MIGRATION_DATABASE_URL` is **unset**, and Neon PITR **`T0`** is unconfirmed (`BLK-01`). Previously verified live Neon object counts: `71/71` tables owned by `revy_migration_owner`, `revy_app_user` grants, `9/9` triggers `'O'`, `3/3` `SECURITY DEFINER` routines, `0` CRM rows, active BMS rows (`users=73`, `roles=6`, `employees=25`, `audit_logs=1326`, `breakfast_records=17`, `breakfast_temporary_requests=2`).

---

## 7. Business Approvals Available (`D-01` – `D-14`)

- **Written Approvals Confirmed:** **`0 / 14`** (`NONE`). Every decision (`D-01`–`D-14`, including `D-04`/`D-05`/`D-08` N/A confirmations) remains **`Pending approval`**, **`Deferred`**, or **`Blocked by external dependency`**. Full 14-row matrix maintained in [PHASE4_DECISION_APPROVAL_MATRIX.md](file:///c:/Users/kavav/OneDrive/Desktop/REVY/Revy_Portal/docs/phase4/PHASE4_DECISION_APPROVAL_MATRIX.md).

---

## 8. Outstanding External Dependencies

| ID | Missing External Dependency | Owner | Work Packages Blocked |
|---|---|---|---|
| **`EXT-01` (`BLK-01`)** | `revy_app_user` (`DATABASE_URL`), `revy_migration_owner` (`MIGRATION_DATABASE_URL`), Neon PITR `T0` confirmation | Database Owner | `WP-4.0` closure + all Phase 4 deployments |
| **`EXT-02` (`D-07`)** | Canonical `ims_products` SKU Master & MOQ dataset | Head of Commercial / MD | `WP-4.2` |
| **`EXT-03` (`D-09`)** | Written Finance policy for statutory GST invoice series & lifecycle | CFO / Finance Manager | `WP-4.4` |
| **`EXT-04` (`D-10`)** | Written Finance specification for HSN/SAC GST rules, receipts & UTR reconciliation | CFO / Finance Manager | `WP-4.4` |
| **`EXT-05` (`D-03`, `D-06`)** | `FS`/`WWT`/`BMP`/`SMA` bench worksheet templates & custody SOP | R&D Head / Lab Admin | `WP-4.1` |

---

## 9. Work Packages Eligible for Execution Right Now

- **`WP-4.0` (Partial Non-Conflicting Technical & Security Hardening Only):** Eligible now (security inspection, additional non-breaking input/upload hardening, governance/audit/test documentation). Live-Neon closure (`BLK-01`) awaits Database Owner; legacy 32-test remediation (`P4-OPS-04`) awaits `D-11`/`D-12`/`D-14`.
- **`WP-4.1`, `WP-4.2`, `WP-4.3`, `WP-4.4`, `WP-4.5`:** **Not eligible for coding** until their gating written decisions (`D-01`–`D-14`), external datasets/specs, and `BLK-01` closure are completed.

---

## 10. Recommended Execution Order

1. **Immediate (`WP-4.0` Closure):** Database Owner executes [PHASE4_DB_OWNER_HANDOVER.md](file:///c:/Users/kavav/OneDrive/Desktop/REVY/Revy_Portal/docs/phase4/PHASE4_DB_OWNER_HANDOVER.md) (`backend/.env` + Neon PITR `T0`); Engineering runs live-Neon FastAPI startup + `verify_alembic_schema()` + live-Neon Chrome E2E.
2. **First Functional Package (`WP-4.3` — Consultancy Activation & Milestones):** Unlock via signed `D-01` & `D-02` ([PHASE4_WP43_APPROVAL_REQUEST.md](file:///c:/Users/kavav/OneDrive/Desktop/REVY/Revy_Portal/docs/phase4/PHASE4_WP43_APPROVAL_REQUEST.md)), then execute [PHASE4_WP43_TECHNICAL_DESIGN.md](file:///c:/Users/kavav/OneDrive/Desktop/REVY/Revy_Portal/docs/phase4/PHASE4_WP43_TECHNICAL_DESIGN.md).
3. **In Parallel (`D-11`, `D-12`, `D-14`, `D-04`/`D-05`/`D-08`):** Ratify Commercial/Funnel/Closure rules -> execute `WP-4.0 Part B` test/code cleanup, then **`WP-4.5`** (`D-13`).
4. **External-Dataset-Gated Streams (`WP-4.1`, `WP-4.2`, `WP-4.4`):** Execute once R&D (`EXT-05`), Commercial (`EXT-02`), and Finance (`EXT-03`, `EXT-04`) deliver written specs and sign-offs.
