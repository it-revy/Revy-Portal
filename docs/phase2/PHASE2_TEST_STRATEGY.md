# PHASE 2: TEST STRATEGY & VERIFICATION MATRIX

**Document ID:** `PHASE2_TEST_STRATEGY.md`  
**Phase:** Phase 2 — Technical Architecture & Implementation Design (Design Only)  
**Status:** Final Phase 2 Revision — All RBAC, Activation Conflict & Paired Audit Classification Tests Aligned

---

## 1. Testing Principles & Dual-Target Execution

1. **SQLite Fast Suite + Mandatory PostgreSQL CI Target:**
   - SQLAlchemy `before_flush` immutability & audit guards run in both SQLite (`tests/conftest.py`) and PostgreSQL.
   - PostgreSQL triggers (`trg_audit_logs_append_only`, `trg_pi_master_immutable`, `trg_pi_revision_immutable`, `trg_pi_item_immutable`, `trg_quotation_immutable`, `trg_quotation_item_immutable`), `pg_advisory_xact_lock`, `SELECT ... FOR UPDATE`, partial unique indexes, and Alembic Migrations 1–4 (`b1c2d3e4f5a6` → `e4f5a6b7c8d9`) **must execute on a live PostgreSQL instance**.
2. **Pre-Existing Baseline Failures Tracked & Fixed in Phase 8:**
   - `test_quotation_save_single_current`
   - `test_proforma_invoice_preview_no_sequence_consumed`
   - `test_opportunity_won_lost_reopen_workflow`

---

## 2. Mandatory Release-Blocking Test Groups

### Test Group TC-ACT: Activation Conflict (All 3 Scenarios), Two-Step Replacement & Orphaned Active PI Reconciliation

- **TC-ACT-01 (Active Quotation + Active PI Two-Transaction Replacement):**
  1. Activate `Draft V1` on `Opp1` → succeeds (`200 OK`), sets `V1.status = 'Activated'`, `PI1.is_active = true`, logs `CRM_QUOTATION_ACTIVATED` + `CRM_PROFORMA_INVOICE_CREATED`.
  2. Create `Draft V2` on `Opp1` and call `POST /crm/quotations/{V2.id}/activate` while `V1` (`is_active = true`) and `PI1` (`is_active = true`) remain active:
     - Assert **`409 Conflict`** (`error_code = 'ACTIVE_QUOTATION_EXISTS'`), populated `activeQuotationId`/`activeQuotationNumber`/`activeVersion`, populated `activePiId`/`activePiNumber`/`activePiStatus`/`activePiLifecycleOrigin`, and `resolutionMode = 'DEACTIVATE_QUOTATION'`.
     - Assert **zero silent deactivation**, **zero `CrmSequence` PI numbers consumed**, `V1`/`PI1` remain `is_active = true`, and `CRM_QUOTATION_ACTIVATION_CONFLICT` is logged.
  3. User confirms replacement and calls `POST /crm/quotations/{V1.id}/deactivate` (Transaction 1, tested both with explicit `reason` and omitted `reason` per `UQ-03`):
     - Assert `V1.status = 'Deactivated'`, `V1.is_active = false`, `PI1.is_active = false`, `PI1.status = 'Issued'`, and `CRM_QUOTATION_DEACTIVATED` + `CRM_PROFORMA_INVOICE_DEACTIVATED` committed cleanly.
  4. Client calls `POST /crm/quotations/{V2.id}/activate` (Transaction 2):
     - Assert `V2.status = 'Activated'`, `PI2` created (`REVY/PI/{FY}/{next}`, `is_active = true`), and activation audit records (`CRM_FINANCIAL_CALCULATED`, `CRM_QUOTATION_ACTIVATED`, `CRM_PROFORMA_INVOICE_CREATED`, `CRM_PI_SNAPSHOT_CREATED`) remain separate from Transaction 1's deactivation audit records.

- **TC-ACT-02 (Active Quotation WITHOUT Active PI):**
  1. Seed an Opportunity with `V_legacy_active` (`status = 'Activated'`, `is_active = true`, **no** active PI row) alongside `Draft V2`.
  2. Call `POST /crm/quotations/{V2.id}/activate`:
     - Assert **`409 Conflict`** (`error_code = 'ACTIVE_QUOTATION_EXISTS'`), populated `activeQuotationId = V_legacy_active.id`, `activeQuotationNumber`, `activeVersion`, **all four PI fields `null`** (`activePiId = None`, `activePiNumber = None`, `activePiStatus = None`, `activePiLifecycleOrigin = None`), and `resolutionMode = 'DEACTIVATE_QUOTATION'`.
     - Assert **zero silent deactivation**, **zero `CrmSequence` PI numbers consumed**, and `CRM_QUOTATION_ACTIVATION_CONFLICT` logged.
  3. Confirm replacement via `POST /crm/quotations/{V_legacy_active.id}/deactivate` (Transaction 1: succeeds cleanly leaving quotation `Deactivated` with zero PI mutations), then retry `POST /crm/quotations/{V2.id}/activate` (Transaction 2: succeeds and issues new PI).

- **TC-ACT-03 (Orphaned / Legacy Active PI WITHOUT Active Quotation):**
  1. Seed an Opportunity with `PI_orphan` (`is_active = true`, `status = 'Issued'`, `lifecycle_origin = 'LEGACY'`, `quotation_id = NULL` — and a second fixture where `quotation_id` points to a `Deactivated` quotation) alongside `Draft V1` (no `Activated` quotation).
  2. Call `POST /crm/quotations/{V1.id}/activate`:
     - Assert **`409 Conflict`** (`error_code = 'ACTIVE_QUOTATION_EXISTS'`), **all three active quotation fields `null`** (`activeQuotationId = None`, `activeQuotationNumber = None`, `activeVersion = None`), populated active PI metadata (`activePiId = PI_orphan.id`, `activePiNumber = PI_orphan.pi_number`, `activePiStatus = 'Issued'`, `activePiLifecycleOrigin = 'LEGACY'`), and `resolutionMode = 'ADMIN_RECONCILE_ORPHANED_PI'`.
     - Assert **zero silent deactivation**, **zero `CrmSequence` increments**, and verify client/UI flow never invokes `POST /crm/quotations/None/deactivate` or `/quotations//deactivate`.
  3. Call `POST /crm/proforma-invoices/{PI_orphan.id}/reconcile-deactivate` as `CRM_SALES_MANAGER` → assert **`403 FORBIDDEN`** (`CRM_ADMIN` only); call as `CRM_ADMIN` with empty `reason` → **`422 REASON_REQUIRED`**.
  4. Call `POST /crm/proforma-invoices/{PI_orphan.id}/reconcile-deactivate` as `CRM_ADMIN` with valid `reason` → succeeds (`200 OK`), sets `PI_orphan.is_active = false`, retains `status = 'Issued'`, logs `CRM_ORPHANED_PI_RECONCILED_DEACTIVATED`.
  5. Retry `POST /crm/quotations/{V1.id}/activate` → succeeds (`200 OK`).

### Test Group SEC-01: Concurrent Parent Account Hierarchy Cycle Prevention

- PostgreSQL multi-connection race: Thread 1 updates `A.parent_account_id = B.id` while Thread 2 simultaneously updates `B.parent_account_id = A.id`.
- Assert **exactly one** succeeds (`200 OK`), the second rejects with **`422 ACCOUNT_HIERARCHY_CYCLE`**, self-parent rejects via API and `ck_accounts_no_self_parent`, and zero cycles exist post-run.

### Test Group SEC-02: Append-Only Audit Log Enforcement

- **SEC-02A (ORM `before_flush`):** Mutating or deleting an `AuditLog` in SQLAlchemy raises `PermissionDeniedError` / `AuditImmutabilityError` (SQLite & PG).
- **SEC-02B (PostgreSQL `trg_audit_logs_append_only`):** Raw SQL `UPDATE audit_logs` and `DELETE FROM audit_logs` fail with PostgreSQL `SQLSTATE 42501`.
- **SEC-02C (HTTP API):** `POST`/`PUT`/`PATCH`/`DELETE` on `/crm/audit-logs` rejected cleanly (`405`/`403`).

### Test Group SEC-03: Strict Paired `(action, entity_type)` Audit Classification, App Preservation & Negative Matrix

Run Alembic Migration 2 (`c2d3e4f5a6b7`, enforcing all 75 distinct verified `(action, entity_type)` pairs in `verified_crm_audit_map`) against pre-seeded `audit_logs` rows covering all five required test cases:
1. **Valid CRM Action with Correct Canonical CRM Entity Type (Positive):**
   - `(application = 'BREAKFAST', action = 'CRM_ACCOUNT_CREATED', entity_type = 'ACCOUNT')`, `(application = NULL, action = 'CRM_PROFORMA_INVOICE_EDITED', entity_type = 'PROFORMA_INVOICE')`, and legacy `entity_type = NULL` with `application = 'BREAKFAST'`, `action = 'CRM_ACCOUNT_CREATED'` & `target_record_id` matching an `accounts.id` row → **classified as `application = 'CRM'`**.
2. **Valid CRM Action with Unrelated Entity Type (Negative):**
   - `(application = 'BREAKFAST', action = 'CRM_ACCOUNT_CREATED', entity_type = 'BREAKFAST_ORDER')`, `(application = 'BREAKFAST', action = 'CRM_QUOTATION_CREATED', entity_type = 'UNRELATED_ENTITY')`, and `(application = 'BREAKFAST', action = 'CRM_ACCOUNT_CREATED', entity_type = NULL, target_record_id = 'missing-id')` → **MUST remain `application = 'BREAKFAST'` (NOT CRM)**, proving classification never relies on `action` alone.
3. **Unlisted `CRM_`-Prefixed Action with Canonical CRM Entity Type (Negative):**
   - `(application = 'BREAKFAST', action = 'CRM_UNRELATED_EXTERNAL_WEBHOOK', entity_type = 'ACCOUNT')`, `(application = 'BREAKFAST', action = 'CRM_CUSTOM_SANDBOX_EVENT', entity_type = 'QUOTATION')`, and `(application = 'BREAKFAST', action = 'CRM-FAKE-HYPHEN', entity_type = 'LEAD')` → **MUST remain `application = 'BREAKFAST'` (NOT CRM)**.
4. **Non-CRM Action with Canonical CRM Entity Type (Negative):**
   - `(application = 'BREAKFAST', action = 'USER_LOGIN', entity_type = 'ACCOUNT')`, `(application = 'BREAKFAST', action = 'BREAKFAST_ORDER_CREATED', entity_type = 'PROFORMA_INVOICE')`, `(application = 'BREAKFAST', action = 'EMPLOYEE_HARD_DELETED', entity_type = 'CONTACT')` → **MUST remain `application = 'BREAKFAST'` (NOT CRM)**.
5. **Existing Explicit Other Application Classification with Matching `(action, entity_type)` (Negative):**
   - `(application = 'PLATFORM', action = 'CRM_ACCOUNT_CREATED', entity_type = 'ACCOUNT')` and `(application = 'OTHER_APP', action = 'CRM_USER_ROLE_CHANGED', entity_type = 'CRM_USER')` → **MUST remain `'PLATFORM'` / `'OTHER_APP'` (NOT overwritten to `'CRM'`)**, verifying only eligible legacy values (`NULL`, `''`, `'BREAKFAST'`) are reclassified.
6. Assert `trg_audit_logs_append_only` is installed and enforced **only after** Steps 1–5 complete (subsequent `UPDATE`/`DELETE` fails with `SQLSTATE 42501`).

### Test Group SEC-04: Legacy PI `quotation_id` Nullability, `is_active DEFAULT false` & Backfill

- Seed pre-Migration 4 PIs: standalone PI with `quotation_id = NULL` (`status = 'Issued'`) + historical `Q_legacy` referenced by two PIs (`PI_old_1`, `PI_old_2`, both `status = 'Issued'`) on the same Opportunity.
- Assert Migration 4 (`e4f5a6b7c8d9`) preserves `quotation_id = NULL` on standalone PI (`lifecycle_origin = 'LEGACY'`) and preserves `PI_old_1` and `PI_old_2`; sets `is_active = true` on at most 1 latest `Issued` PI per Opportunity and `false` elsewhere; new SQL inserts without `is_active` default to `false`; `'ACTIVATION'` PI with `quotation_id = NULL` fails `ck_crm_pi_activation_has_quote`; two `'ACTIVATION'` PIs for the same `quotation_id` fail `uq_crm_pi_quotation_id_activation`.

### Test Group SEC-05: PI Master, Revision, Item, Quotation & Snapshot Rendering Immutability

- **SEC-05A (PI Master Raw SQL Tampering):** Raw SQL `DELETE` and `UPDATE` on `pi_number`, `opportunity_id`, `quotation_id`, `account_id`, `current_revision_number`, `financial_year`, `status`, or `lifecycle_origin` on `crm_proforma_invoices` **each fail `SQLSTATE 42501`** (`trg_pi_master_immutable`); controlled deactivation (`is_active: true -> false`, `deactivated_at`, `deactivated_by_id`) leaving `status = 'Issued'` untouched succeeds.
- **SEC-05B (Revision, Item & Quotation Immutability):** Raw SQL `UPDATE`/`DELETE` on `crm_proforma_invoice_revisions`, `crm_proforma_invoice_items`, `crm_opportunity_quotation_items` (when parent is `Activated`/`Deactivated`), and locked columns of `crm_opportunity_quotations` fail `SQLSTATE 42501`; ORM `before_flush` raises `ImmutableDocumentError`; HTTP mutation on non-Draft quote returns `409 QUOTATION_IMMUTABLE`; direct PI create/edit/revision APIs return `403`.
- **SEC-05C (Strict Snapshot HTML Rendering):** Capture `render_stored_revision_html(PI1)`, mutate live `Account`, `Service`, and `TaxConfiguration`, re-render `PI1`, and assert exact snapshot preservation with zero live-table leakage.

### Test Group SEC-06: Activation Idempotency & Tax Configuration / Currency Matrix

1. Same-key replay (`200 OK`, `idempotentReplay: true`, 1 sequence); wrong/missing key on `Activated` quote (`409 QUOTATION_ALREADY_ACTIVATED`); cross-quote reused key (`409 IDEMPOTENCY_KEY_REUSED`); 2-thread PostgreSQL same-key race (zero duplicate PIs).
2. Omitted `taxConfigurationId`: `0` active configs for `INTRA_STATE`/`INTER_STATE` → `422 TAX_CONFIGURATION_NOT_FOUND`; `>1` active configs → `422 AMBIGUOUS_TAX_CONFIGURATION`; `1` active match → succeeds.
3. Inactive config or wrong component rate signs → `422 INVALID_TAX_CONFIGURATION`.
4. GSTIN / address-state mismatch (`address_snapshot.gstin` vs `address_snapshot.state` vs `taxType`) → `422 GSTIN_STATE_MISMATCH` unless `confirmStateMismatch = true`.
5. Foreign currency (`USD`) with `INTER_STATE` computes GST in `USD` using `crm_currencies.symbol = '$'` (never automatically treated as `EXEMPT`).

### Test Group SEC-07: Parent Account Address Inheritance & Sync Rules (`DEC-04`)

1. Initial Parent selection copies **missing** structured Office, Billing, and Shipping fields from Parent while preserving child-entered fields.
2. Parent replacement without `addressSync: true` updates `parent_account_id` and preserves all existing child structured addresses.
3. Parent replacement with explicit `addressSync: true` copies Parent structured addresses onto child Account without modifying `Activated`/`Deactivated` quotations or issued PIs.

### Test Group SEC-08: Standardized RBAC Verification Matrix (All 8 Role Personas)

Verify all endpoints across **all 8 role personas** (`IT_ADMIN`, `DIRECTOR`, `CRM_ADMIN`, `CRM_SALES_MANAGER`, `CRM_SALES_EXECUTIVE`, `CRM_SALES_COORDINATOR`, `CRM_FINANCE_MANAGER`, `BMS_ADMIN`):

1. **All 3 Sales Roles (`CRM_SALES_MANAGER`, `CRM_SALES_EXECUTIVE`, `CRM_SALES_COORDINATOR`) + `CRM_ADMIN` (+ Global Admins `IT_ADMIN`, `DIRECTOR`):**
   - `200`/`201` on create Draft, edit Draft, clone Version, **activate quotation (`POST .../activate`)**, **deactivate quotation (`POST .../deactivate`)**, view quotations, and view/print Proforma Invoices.
2. **`CRM_FINANCE_MANAGER` (Strictly Read-Only):**
   - `200 OK` on `GET` quotations, `GET /crm/commercial/opportunities`, and `GET` view/print Proforma Invoices.
   - **`403 FORBIDDEN`** on create Draft, edit Draft, clone Version, activate quotation, deactivate quotation, Account create/edit, and `GET /crm/audit-logs`.
3. **CRM Audit Log Viewing (`GET /crm/audit-logs`, `/export` via `require_crm_audit_viewer`):**
   - **`200 OK` STRICTLY for `CRM_ADMIN`** (scoped to `application = 'CRM'`).
   - **`403 FORBIDDEN`** for `CRM_SALES_MANAGER`, `CRM_SALES_EXECUTIVE`, `CRM_SALES_COORDINATOR`, `CRM_FINANCE_MANAGER`, `BMS_ADMIN`, and for Global Admins (`IT_ADMIN`, `DIRECTOR`) **when not holding the `CRM_ADMIN` module role** (confirming no silent wildcard broadening).
4. **Cross-Module Audit Isolation (`GET /audit-logs`):**
   - `CRM_ADMIN` (without `BMS_ADMIN` / Global Admin) receives `403 FORBIDDEN` on Breakfast audit logs.
5. **Direct PI Write Shutdown:** All **8** role personas receive `403 FORBIDDEN` on direct `POST/PUT/PATCH/DELETE /proforma-invoices` and `POST .../revisions`.
