# PHASE 2: PHASED IMPLEMENTATION EXECUTION PLAN (PHASE 3–10 ROADMAP)

**Document ID:** `PHASE2_IMPLEMENTATION_PLAN.md`  
**Phase:** Phase 2 — Technical Architecture & Implementation Design (Design Only)  
**Status:** Final Phase 2 Revision — All RBAC, Conflict, Immutability & Paired Audit Classification Updates Applied

---

## 1. Execution Gate

This document defines the exact implementation sequence for Phases 3–10. **No code, Alembic migration, DB record, or config change is performed in Phase 2.** Phase 3 begins only after explicit user sign-off.

---

## 2. Work Breakdown Structure

### Phase 3: Alembic Migrations (`b1c2d3e4f5a6` → `e4f5a6b7c8d9`)
1. **`b1c2d3e4f5a6` (`down_revision = 'a4b5c6d7e8f9'`):** Structured Account Office/Billing/Shipping columns, reconciliation columns (`address_reconciliation_status DEFAULT 'NOT_REVIEWED'` in `('NOT_REVIEWED', 'PARTIALLY_RECONCILED', 'VERIFIED')`, never auto-`VERIFIED`), `ck_accounts_no_self_parent`, `ck_accounts_addr_recon_status`.
2. **`c2d3e4f5a6b7` (`down_revision = 'b1c2d3e4f5a6'`):** Audit table columns (`actor_user_id`, `entity_type`, `version_reference`, `reason`), index `ix_audit_logs_application_ts`, eligible-legacy (`NULL`, `''`, `'BREAKFAST'` only) target evidence check + strict paired `(action, entity_type)` backfill against all 75 distinct verified backend CRM pairs (preserving explicit non-CRM applications, strictly before trigger), then install `trg_audit_logs_append_only` (`prevent_audit_log_mutation()`).
3. **`d3e4f5a6b7c8` (`down_revision = 'c2d3e4f5a6b7'`):** Quotation lifecycle/lineage/snapshot/idempotency columns (`reference_name`, `parent_version_id`, `selected_address_type`, `address_snapshot`, `kind_attention_*`, `activation_idempotency_key`, etc.), item updates (`sr_no`, `quantity NUMERIC(18,4)`, `notes`), `uq_crm_opp_quotations_opp_rev`, `uq_crm_opp_one_active_quotation`, `uq_opp_quote_activation_idem`.
4. **`e4f5a6b7c8d9` (`down_revision = 'd3e4f5a6b7c8'`):** Alter `crm_proforma_invoices.quotation_id` nullable with `ON DELETE RESTRICT` across `quotation_id`, `opportunity_id`, and `account_id` FKs (preserving nullable `quotation_id` for standalone `'LEGACY'` PIs rendered from stored snapshots), add `is_active BOOLEAN NOT NULL DEFAULT false`, `lifecycle_origin`, `issued_at`, `deactivated_at`, `deactivated_by_id`, revision snapshot columns, deterministic legacy backfill (preserving standalone `NULL` `quotation_id` and multi-PI legacy records, setting `is_active = true` on at most 1 latest `Issued` PI per Opportunity), partial UKs `uq_crm_pi_quotation_id_activation` and `uq_crm_pi_one_active_per_opp`, `ck_crm_pi_activation_has_quote`, and DB immutability triggers (`trg_pi_master_immutable`, `trg_pi_revision_immutable`, `trg_pi_item_immutable`, `trg_quotation_immutable`, `trg_quotation_item_immutable`).

### Phase 4: RBAC, Core ORM Guards, Audit API & Parent Account Inheritance
1. Standardize `crm/permissions.py`, `core/init_roles.py`, and `core/init_modules.py` with `crm.quotation.view`, `crm.quotation.write`, `crm.quotation.activate`, `crm.pi.view`, `crm.audit.view`:
   - Grant `crm.quotation.write` and `crm.quotation.activate` to **all Sales roles** (`CRM_SALES_MANAGER`, `CRM_SALES_EXECUTIVE`, `CRM_SALES_COORDINATOR`) + `CRM_ADMIN` (and Global Admins `IT_ADMIN`/`DIRECTOR` via `*`).
   - Enforce **`CRM_FINANCE_MANAGER` read-only**: `crm.quotation.view` & `crm.pi.view` only (`403` on create Draft, edit Draft, clone Version, activate, deactivate).
   - Implement explicit `require_crm_audit_viewer` on `GET /crm/audit-logs` & `/export` restricting CRM audit viewing strictly to **`CRM_ADMIN`** (`403` for `CRM_SALES_MANAGER`, operational sales, `CRM_FINANCE_MANAGER`, `BMS_ADMIN`, and Global Admins without explicit `CRM_ADMIN` membership).
2. Register SQLAlchemy `before_flush` guards for append-only `AuditLog` and immutable `ProformaInvoice` / `ProformaInvoiceRevision` / `ProformaInvoiceItem` / locked `OpportunityQuotation` & items.
3. Update `AccountService` (`service.py:1234-1246`):
   - Acquire `pg_advisory_xact_lock(hashtext('crm_account_hierarchy'))` + ID-sorted `FOR UPDATE` locks for cycle prevention.
   - Implement unified `DEC-04` rules: initial parent copies missing structured addresses only; parent replacement preserves existing child addresses; explicit `addressSync=true` confirmation copies parent structured addresses.

### Phase 5: Financial Engine Consolidation & Tax Validation
1. Consolidate duplicate `money`/`format_inr`/`format_qty` helpers from `invoice_service.py` to `financial_service.py`.
2. Update `FinancialCalculator`:
   - Handle omitted `taxConfigurationId` (`0` active -> `422 TAX_CONFIGURATION_NOT_FOUND`; `>1` active -> `422 AMBIGUOUS_TAX_CONFIGURATION`).
   - Validate GSTIN vs address state vs `taxType` (`422 GSTIN_STATE_MISMATCH` unless `confirmStateMismatch=true` is explicitly audited).
   - Never treat foreign currency as auto-EXEMPT; inherit `quotation.currency` + `crm_currencies.symbol` (removing `invoice_service.py:695,815` INR hardcodes).
   - Preserve `ROUND_HALF_UP` (2 decimals) and optional per-line `discountAmount` (`0.00` in Drafts).

### Phase 6: Commercial Lifecycle Service & Strict Snapshot Rendering
1. Consolidate duplicate quotation routes in `catalogue_router.py` into `router.py`; fix `catalogue_service.py:1371` per-item commit bug.
2. Implement Draft CRUD, Version Cloning (`parent_version_id`), Explicit Deactivate (`POST /crm/quotations/{id}/deactivate`, optional `reason` per `UQ-03`, own transaction + audit), **`CRM_ADMIN`-only Orphaned Active PI Reconciliation** (`POST /crm/proforma-invoices/{pi_id}/reconcile-deactivate` with mandatory `reason`), and Atomic Idempotent Activate (`POST /crm/quotations/{id}/activate`, explicit **`409 ACTIVE_QUOTATION_EXISTS`** with nullable `activeQuotation*` fields, nullable `activePiId`/`activePiNumber`/`activePiStatus`/`activePiLifecycleOrigin` fields, and `resolutionMode` across all 3 conflict scenarios — never silent auto-deactivate!).
3. Disable direct PI create/edit/manual revision (`403`), set `is_active = true` only via explicit quotation activation, rewrite `render_stored_revision_html()` to read strictly from snapshots, and align `company_snapshot.bank` vs `bankDetails`.

### Phase 7: Frontend CRM UI (`React 19 + Vite`)
1. `CrmAccountsPage.jsx`: 2-tab structured Office/Billing/Shipping address form, Parent Account `addressSync` confirmation dialog on replacement, reconciliation banner.
2. `CommercialWorkspacePage.jsx` + `QuotationFormPage.jsx`: multi-Draft version tabs, pre-tax Draft editor, `ActivationConfirmModal` (omitted/ambiguous tax selection, GSTIN/state mismatch prompt, foreign currency GST note, client `idempotencyKey`), and `ActiveConflictModal` (when `activeQuotationId != null`, requires user confirmation -> calls `/deactivate` in Transaction 1 -> then `/activate` in Transaction 2; when `activeQuotationId == null`, never calls `/quotations/.../deactivate` and instead surfaces the `CRM_ADMIN` orphaned-PI reconciliation notice); hide write/activate/deactivate actions for `CRM_FINANCE_MANAGER`.
3. `InvoiceDetailPage.jsx`: locked read-only PI viewer (`REVY/PI/{FY}/{0001}`), quotation lineage badge, `Active` vs `Superseded (Issued)` badge.
4. `CrmAuditLogsPage.jsx`: visible & accessible strictly to `CRM_ADMIN`.

### Phase 8–10: Testing, Staging Dry-Run & Production Readiness
1. Repair the 3 pre-existing baseline failures (`test_quotation_save_single_current`, `test_proforma_invoice_preview_no_sequence_consumed`, `test_opportunity_won_lost_reopen_workflow`).
2. Execute full pytest suite + Vite build + all PostgreSQL CI test groups (`TC-ACT`, `SEC-01` through `SEC-08` across all 8 role personas).
3. Execute staging clone migration rehearsal, PITR gate verification, and cutover sign-off.
