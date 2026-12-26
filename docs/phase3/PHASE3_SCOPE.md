# PHASE 3: SCOPE DEFINITION & AUTHORIZED WORK PACKAGE BOUNDARY

**Document ID:** `PHASE3_SCOPE.md`  
**Phase:** Phase 3 — Approved Scope & Planning Record (**Implementation Status: NOT STARTED — Awaiting Explicit Execution Authorization**)  
**Authoritative Baseline:** Approved Phase 2 Docs (`docs/phase2/`): `DEC-01`–`DEC-07`, `BR-001`–`BR-005`, `UQ-01`–`UQ-03`

---

## 1. Approved Phase 3 Governance Decisions (Locked)

| Decision ID | Decision Title | Approved Option | Status | Summary of Binding Boundary |
|---|---|---|---|---|
| **`P3-DEC-01`** | **Phase 3 Scope Boundary** | **Option A — Database Migrations Only** | **APPROVED** | Phase 3 is restricted strictly to **Wave 1 (`P3-T01` to `P3-T04`)** plus PostgreSQL migration/trigger/backward-compatibility verification. **Waves 2–6 are excluded from Phase 3** and require separate future authorization. |
| **`P3-DEC-02`** | **PostgreSQL Test Environment** | **Option A — Existing Dedicated Non-Production PostgreSQL DB (`DATABASE_URL`)** | **APPROVED (Corrected)** | Use the existing `DATABASE_URL` configured in the environment (`backend/.env` — non-production Neon PostgreSQL host `ep-bold-mud-b5210bnt-pooler...`, database `neondb`, `ENVIRONMENT` unset / `'development'`) as the PostgreSQL test connection source; do NOT provision another PostgreSQL instance. Must safely isolate test runs, verify dialect-safe connection handling (`database.py:18` `check_same_thread` guard), validate migrations/constraints/partial indexes/triggers against PG, and never expose credentials or touch production. |
| **`P3-DEC-03`** | **Historical Audit Classification** | **Option A — Conservative Historical Backfill** | **APPROVED** | Only `application IS NULL`, empty/whitespace-only, or case-insensitive `'BREAKFAST'` rows are eligible. Requires exact `(action, entity_type)` pair match across all 75 verified pairs; preserves `'PLATFORM'`, `'AUTH'`, `'LMS'`, `'IMS'`, `'FINANCE'`, `'HR'`, `'OTHER_APP'`; completes **before** `trg_audit_logs_append_only`. Records lacking `target_record_id` / entity proof remain `BREAKFAST`. |
| **Deployment Safety** | **Coordinated Rollout & Compatibility Gate** | **Coordinated Compatibility-Tested Strategy** | **APPROVED** | Never expose a migrated DB to an incompatible existing app release; demonstrate backward compatibility or coordinate app deployment cleanly; verify full upgrade in isolated PG env; confirm PG backup & WAL/PITR point `T0` before any future production execution (separate production authorization required). |

---

## 2. Authorized In-Scope Deliverables (Wave 1 Only: `P3-T01` – `P3-T04`)

When explicit implementation authorization is later granted, Phase 3 is authorized to deliver **only**:

1. **Migration 1 (`b1c2d3e4f5a6`, `down_revision = 'a4b5c6d7e8f9'`):**
   - `accounts` structured Office, Billing, and Shipping address columns (`office_plot_number`, `street_address`, `pin_code`, `billing_*`, `shipping_*`) while preserving legacy `address`, `billing_address`, `shipping_address`.
   - Address reconciliation columns (`address_reconciliation_status` `VARCHAR(30) NOT NULL DEFAULT 'NOT_REVIEWED'`, `address_reconciliation_notes`, `address_reconciled_at`, `address_reconciled_by_id`) and constraints `ck_accounts_no_self_parent`, `ck_accounts_addr_recon_status` (`IN ('NOT_REVIEWED', 'PARTIALLY_RECONCILED', 'VERIFIED')`; never auto-promote legacy Accounts to `'VERIFIED'`).
2. **Migration 2 (`c2d3e4f5a6b7`, `down_revision = 'b1c2d3e4f5a6'`):**
   - `audit_logs` columns (`actor_user_id`, `entity_type`, `version_reference`, `reason`) and indexes (`ix_audit_logs_application_ts`, `ix_audit_logs_actor_user_id`, `ix_audit_logs_entity_type`, `ix_audit_logs_version_ref`).
   - Conservative Step 2B-1 NULL-`entity_type` target evidence resolver + Step 2B-2 75-pair strict `(action, entity_type)` backfill limited to eligible legacy `application` values (`NULL`, whitespace/empty, `'BREAKFAST'`), preserving `'PLATFORM'`, `'AUTH'`, `'LMS'`, `'IMS'`, `'FINANCE'`, `'HR'`, `'OTHER_APP'`.
   - Step 2C PostgreSQL append-only trigger `trg_audit_logs_append_only` (`prevent_audit_log_mutation()`) installed strictly after Step 2B-2 completes.
3. **Migration 3 (`d3e4f5a6b7c8`, `down_revision = 'c2d3e4f5a6b7'`):**
   - `crm_opportunity_quotations` lifecycle, snapshot, Kind Attention, lineage, and idempotency columns (`reference_name`, `parent_version_id`, `selected_address_type`, `address_snapshot`, `kind_attention_title`, `kind_attention_name`, `activated_at`, `activated_by_id`, `deactivated_at`, `deactivated_by_id`, `deactivation_reason`, `activation_idempotency_key`).
   - `crm_opportunity_quotation_items` (`sr_no`, `notes`, `quantity NUMERIC(18,4)`).
   - Indexes & constraints: `uq_crm_opp_quotations_opp_rev`, partial UK `uq_crm_opp_one_active_quotation`, partial UK `uq_opp_quote_activation_idem`.
4. **Migration 4 (`e4f5a6b7c8d9`, `down_revision = 'd3e4f5a6b7c8'`):**
   - `crm_proforma_invoices`: alter `quotation_id` nullable with `ON DELETE RESTRICT` (and enforce `ON DELETE RESTRICT` on `opportunity_id` & `account_id` FKs so referenced quotations/Opportunities/Accounts cannot cascade-delete historical PIs, while preserving standalone `'LEGACY'` PIs with `quotation_id IS NULL` rendered from stored snapshots), add `is_active BOOLEAN NOT NULL DEFAULT false`, `lifecycle_origin`, `issued_at`, `deactivated_at`, `deactivated_by_id`.
   - `crm_proforma_invoice_revisions`: add `reference_name`, `kind_attention_title`, `kind_attention_name`, `address_snapshot`, `discount_amount`, `financial_snapshot`.
   - Deterministic `'LEGACY'` backfill + deterministic at-most-one `is_active = true` `Issued` PI per Opportunity.
   - Constraints & partial UKs: `ck_crm_pi_lifecycle_origin`, `ck_crm_pi_activation_has_quote`, `uq_crm_pi_quotation_id_activation`, `uq_crm_pi_one_active_per_opp`.
   - PostgreSQL immutability triggers: `trg_pi_master_immutable`, `trg_pi_revision_immutable`, `trg_pi_item_immutable`, `trg_quotation_immutable`, `trg_quotation_item_immutable`.
5. **PostgreSQL Migration & Compatibility Test Verification (`P3-DEC-02`, Deployment Safety):**
   - Author & execute isolated PostgreSQL (`DATABASE_URL` non-production test DB, using dialect-safe PG engine configuration avoiding `database.py:18` `check_same_thread` bug) migration/trigger/constraint/compatibility verification tests once implementation is explicitly authorized.

---

## 3. Explicitly Excluded from Phase 3 (Deferred to Future Separately Authorized Phases)

- **Waves 2–6:** Application source code implementation (`crm/permissions.py`, `init_roles.py`, `init_modules.py`, ORM `before_flush`, `/crm/audit-logs`, `AccountService`, `FinancialCalculator`, `CommercialLifecycleService`, `/reconcile-deactivate`, `proforma_invoice.html`, React frontend UI, and Phase 4–8 application regression fixes) is **out of scope for Phase 3**.
- **Not Authorized Now:** Modifying application source code, running migrations against any non-test/production DB, changing approved `docs/phase2/` decisions, or deploying to staging/production.
