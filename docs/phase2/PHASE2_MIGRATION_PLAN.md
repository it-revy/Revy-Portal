# PHASE 2: ALEMBIC MIGRATION, ROLLBACK & RECOVERY PLAN

**Document ID:** `PHASE2_MIGRATION_PLAN.md`  
**Phase:** Phase 2 — Technical Architecture & Implementation Design (Design Only)  
**Status:** Final Phase 2 Revision — Verified Action/Entity Backfill, RBAC, Nullable PI `quotation_id`, `is_active DEFAULT false` & Immutability Triggers  
**Current Verified Alembic Head:** `a4b5c6d7e8f9` (`a4b5c6d7e8f9_add_bms_beverage_tables.py`)  
**Planned Linear Revision Chain:** `a4b5c6d7e8f9` → `b1c2d3e4f5a6` → `c2d3e4f5a6b7` → `d3e4f5a6b7c8` → `e4f5a6b7c8d9`

---

## 1. Exact Alembic Revision Chain & Dependencies

| Order | Revision ID | `down_revision` | Planned Filename | Primary Scope |
|---|---|---|---|---|
| Baseline | `a4b5c6d7e8f9` | `z3a4b5c6d7e8` | `a4b5c6d7e8f9_add_bms_beverage_tables.py` *(existing)* | Current verified repository head |
| **1** | `b1c2d3e4f5a6` | `a4b5c6d7e8f9` | `b1c2d3e4f5a6_crm_account_structured_addresses_and_hierarchy_check.py` | Structured Account addresses, reconciliation status, `ck_accounts_no_self_parent` |
| **2** | `c2d3e4f5a6b7` | `b1c2d3e4f5a6` | `c2d3e4f5a6b7_crm_audit_classification_and_append_only_trigger.py` | `audit_logs` extensions, conservative `entity_type` evidence check + strict `(action, entity_type)` pair classification (before trigger), `trg_audit_logs_append_only` |
| **3** | `d3e4f5a6b7c8` | `c2d3e4f5a6b7` | `d3e4f5a6b7c8_crm_quotation_lifecycle_snapshots_and_idempotency.py` | Quotation lifecycle/snapshot/idempotency columns, item precision, `uq_crm_opp_one_active_quotation` |
| **4** | `e4f5a6b7c8d9` | `d3e4f5a6b7c8` | `e4f5a6b7c8d9_crm_pi_legacy_origin_nullable_quote_and_immutability.py` | Nullable `quotation_id`, `is_active DEFAULT false`, `lifecycle_origin`, deterministic backfill, partial UKs, all document/PI master immutability triggers |

---

## 2. Detailed Migration Specifications

### Migration 1 (`b1c2d3e4f5a6`, `down_revision = 'a4b5c6d7e8f9'`): Account Structured Addresses & Hierarchy Safety

- **Scope (`accounts`):**
  - Add Office, Billing, and Shipping structured columns (`office_plot_number`, `street_address`, `pin_code`, `billing_*`, `shipping_*`) and reconciliation columns (`address_reconciliation_status` `VARCHAR(30) NOT NULL DEFAULT 'NOT_REVIEWED'`, `address_reconciliation_notes`, `address_reconciled_at`, `address_reconciled_by_id`) without modifying legacy `address`, `billing_address`, `shipping_address`. Legacy rows default to `'NOT_REVIEWED'` (or `'PARTIALLY_RECONCILED'` only when non-ambiguous fields coexist with unparsed legacy text) and are never automatically promoted to `'VERIFIED'`.
  - Pre-check for any pre-existing self-parent (`id = parent_account_id`) or cycles before adding constraints.
  - Add `ck_accounts_no_self_parent` (`CHECK (parent_account_id IS NULL OR parent_account_id <> id)`), `ck_accounts_addr_recon_status` (`CHECK (address_reconciliation_status IN ('NOT_REVIEWED', 'PARTIALLY_RECONCILED', 'VERIFIED'))`), `ix_accounts_pin_code`, `ix_accounts_addr_recon_status`, and ensure `ix_crm_accounts_parent_account_id`.

### Migration 2 (`c2d3e4f5a6b7`, `down_revision = 'b1c2d3e4f5a6'`): Strict `(action, entity_type)` Audit Classification & Append-Only Trigger

- **Step 2A — Add Columns & Indexes (`audit_logs`):**
  - Add `actor_user_id`, `entity_type VARCHAR(60) NULL`, `version_reference`, `reason`.
  - Create indexes `ix_audit_logs_application_ts` on `(application, timestamp)`, `ix_audit_logs_actor_user_id`, `ix_audit_logs_entity_type`, `ix_audit_logs_version_ref`.
- **Step 2B-1 — Conservative Null-`entity_type` Evidence Resolver (NEVER overwrites populated `entity_type` OR unrelated apps, NEVER infers from `action` alone):**
  - **Eligible Legacy Application Values:** Verified from `backend/app/audit/model.py:14` and `audit/repository.py:15` (`default="BREAKFAST"` when callers omit `application`). Only rows where `(application IS NULL OR TRIM(application) = '' OR UPPER(application) = 'BREAKFAST')` are eligible for historical backfill. Existing explicit classifications belonging to any other application (`'PLATFORM'`, `'AUTH'`, `'LMS'`, `'IMS'`, `'FINANCE'`, `'HR'`, `'OTHER_APP'`, `'CRM'`) are **strictly preserved untouched**.
  - Verified from `backend/app/audit/service.py`: only legacy CRM calls passing `recordId` (`CRM_ACCOUNT_*`, `CRM_CONTACT_*`, `CRM_LEAD_*`, `CRM_OPPORTUNITY_CREATED`, `CRM_COMMUNICATION_LOGGED`, `CRM_PROFORMA_INVOICE_EDITED`, `CRM_USER_ACCESS_*`, `CRM_USER_ROLE_CHANGED`) populated `target_record_id`. Only for eligible legacy rows where `entity_type IS NULL` and `target_record_id IS NOT NULL`, resolve `entity_type` if the referenced ID exists in the corresponding canonical CRM table:
  ```sql
  UPDATE audit_logs SET entity_type = 'ACCOUNT'
  WHERE entity_type IS NULL AND target_record_id IS NOT NULL
    AND (application IS NULL OR TRIM(application) = '' OR UPPER(application) = 'BREAKFAST')
    AND action IN ('CRM_ACCOUNT_CREATED', 'CRM_ACCOUNT_UPDATED')
    AND EXISTS (SELECT 1 FROM accounts a WHERE a.id = audit_logs.target_record_id);

  UPDATE audit_logs SET entity_type = 'CONTACT'
  WHERE entity_type IS NULL AND target_record_id IS NOT NULL
    AND (application IS NULL OR TRIM(application) = '' OR UPPER(application) = 'BREAKFAST')
    AND action IN ('CRM_CONTACT_CREATED', 'CRM_CONTACT_UPDATED')
    AND EXISTS (SELECT 1 FROM contacts c WHERE c.id = audit_logs.target_record_id);

  UPDATE audit_logs SET entity_type = 'LEAD'
  WHERE entity_type IS NULL AND target_record_id IS NOT NULL
    AND (application IS NULL OR TRIM(application) = '' OR UPPER(application) = 'BREAKFAST')
    AND action IN ('CRM_LEAD_CREATED', 'CRM_LEAD_REASSIGNED', 'CRM_LEAD_STATUS_CHANGED', 'CRM_LEAD_QUALIFIED', 'CRM_LEAD_DISQUALIFIED')
    AND EXISTS (SELECT 1 FROM leads l WHERE l.id = audit_logs.target_record_id);

  UPDATE audit_logs SET entity_type = 'COMMUNICATION'
  WHERE entity_type IS NULL AND target_record_id IS NOT NULL
    AND (application IS NULL OR TRIM(application) = '' OR UPPER(application) = 'BREAKFAST')
    AND action = 'CRM_COMMUNICATION_LOGGED'
    AND EXISTS (SELECT 1 FROM lead_communications ch WHERE ch.id = audit_logs.target_record_id);

  UPDATE audit_logs SET entity_type = 'OPPORTUNITY'
  WHERE entity_type IS NULL AND target_record_id IS NOT NULL
    AND (application IS NULL OR TRIM(application) = '' OR UPPER(application) = 'BREAKFAST')
    AND action = 'CRM_OPPORTUNITY_CREATED'
    AND EXISTS (SELECT 1 FROM crm_opportunities o WHERE o.id = audit_logs.target_record_id);

  UPDATE audit_logs SET entity_type = 'PROFORMA_INVOICE'
  WHERE entity_type IS NULL AND target_record_id IS NOT NULL
    AND (application IS NULL OR TRIM(application) = '' OR UPPER(application) = 'BREAKFAST')
    AND action = 'CRM_PROFORMA_INVOICE_EDITED'
    AND EXISTS (SELECT 1 FROM crm_proforma_invoices p WHERE p.id = audit_logs.target_record_id);

  UPDATE audit_logs SET entity_type = 'CRM_USER'
  WHERE entity_type IS NULL AND target_record_id IS NOT NULL
    AND (application IS NULL OR TRIM(application) = '' OR UPPER(application) = 'BREAKFAST')
    AND action IN ('CRM_USER_ACCESS_GRANTED', 'CRM_USER_ACCESS_REVOKED', 'CRM_USER_ROLE_CHANGED')
    AND EXISTS (SELECT 1 FROM users u WHERE u.id = audit_logs.target_record_id);
  ```
- **Step 2B-2 — Strict Paired `(action, entity_type)` Classification Backfill (Executed BEFORE Trigger):**
  - Enforces **ALL THREE** criteria simultaneously across all **75 distinct verified `(action, entity_type)` pairs** in `verified_crm_audit_map`: (1) eligible legacy `application` (`NULL`, `''`, or `'BREAKFAST'`), (2) exact verified historical action, AND (3) matching canonical CRM `entity_type`. Records belonging to other applications (`'PLATFORM'`, `'AUTH'`, `'OTHER_APP'`, etc.), valid actions with unrelated/NULL `entity_type`, unlisted `CRM_*` actions, or non-CRM actions with CRM entity types are **NOT** classified as `'CRM'`:
  ```sql
  WITH verified_crm_audit_map(action, entity_type) AS (
      VALUES
          ('CRM_ACCOUNT_CREATED', 'ACCOUNT'),
          ('CRM_ACCOUNT_UPDATED', 'ACCOUNT'),
          ('CRM_CONTACT_CREATED', 'CONTACT'),
          ('CRM_CONTACT_UPDATED', 'CONTACT'),
          ('CRM_LEAD_CREATED', 'LEAD'),
          ('CRM_LEAD_REASSIGNED', 'LEAD'),
          ('CRM_LEAD_STATUS_CHANGED', 'LEAD'),
          ('CRM_LEAD_QUALIFIED', 'LEAD'),
          ('CRM_LEAD_DISQUALIFIED', 'LEAD'),
          ('CRM_CUSTOMER_RESPONSE_RECORDED', 'LEAD'),
          ('CRM_NURTURING_ACTIVITY_COMPLETED', 'LEAD'),
          ('CRM_NURTURING_ACTIVITY_RESCHEDULED', 'LEAD'),
          ('CRM_NURTURING_ACTIVITY_SKIPPED', 'LEAD'),
          ('CRM_NURTURING_PAUSED', 'LEAD'),
          ('CRM_NURTURING_RESUMED', 'LEAD'),
          ('CRM_NURTURING_CANCELLED', 'LEAD'),
          ('CRM_COMMUNICATION_LOGGED', 'COMMUNICATION'),
          ('CRM_OPPORTUNITY_CREATED', 'OPPORTUNITY'),
          ('CRM_OPPORTUNITY_STAGE_CHANGED', 'OPPORTUNITY'),
          ('CRM_OPPORTUNITY_UPDATED', 'OPPORTUNITY'),
          ('CRM_OPPORTUNITY_ORDER_CONFIRMED', 'OPPORTUNITY'),
          ('CRM_OPPORTUNITY_PAYMENT_TRACKING_STARTED', 'OPPORTUNITY'),
          ('CRM_OPPORTUNITY_MARKED_DORMANT', 'OPPORTUNITY'),
          ('CRM_OPPORTUNITY_REACTIVATED', 'OPPORTUNITY'),
          ('CRM_OPPORTUNITY_REQUIREMENTS_ROUTED', 'OPPORTUNITY'),
          ('CRM_OPPORTUNITY_REOPENED', 'OPPORTUNITY'),
          ('CRM_MILESTONE_CREATED', 'MILESTONE'),
          ('CRM_MILESTONE_STATUS_CHANGED', 'MILESTONE'),
          ('CRM_MILESTONE_DELETED', 'MILESTONE'),
          ('CRM_QUOTATION_CREATED', 'QUOTATION'),
          ('CRM_QUOTATION_UPDATED', 'QUOTATION'),
          ('CRM_QUOTATION_SUBMITTED', 'QUOTATION'),
          ('CRM_QUOTATION_APPROVED', 'QUOTATION'),
          ('CRM_QUOTATION_REJECTED', 'QUOTATION'),
          ('CRM_QUOTATION_SHARED', 'QUOTATION'),
          ('CRM_QUOTATION_REVISED', 'QUOTATION'),
          ('CRM_QUOTATION_SAVED', 'QUOTATION'),
          ('CRM_QUOTATION_ITEM_ADDED', 'QUOTATION_ITEM'),
          ('CRM_QUOTATION_PACKAGE_ADDED', 'QUOTATION_ITEM'),
          ('CRM_QUOTATION_ADDON_ADDED', 'QUOTATION_ITEM'),
          ('CRM_QUOTATION_CUSTOM_ITEM_ADDED', 'QUOTATION_ITEM'),
          ('CRM_QUOTATION_ITEM_REMOVED', 'QUOTATION_ITEM'),
          ('CRM_PROFORMA_INVOICE_CREATED', 'PROFORMA_INVOICE'),
          ('CRM_PROFORMA_INVOICE_EDITED', 'PROFORMA_INVOICE'),
          ('CRM_PROFORMA_INVOICE_REVISED', 'PROFORMA_INVOICE'),
          ('CRM_COMPANY_SETTINGS_UPDATED', 'COMPANY_SETTINGS'),
          ('CRM_COMPANY_SIGNATURE_UPLOADED', 'COMPANY_SETTINGS'),
          ('CRM_COMPANY_SIGNATURE_REMOVED', 'COMPANY_SETTINGS'),
          ('CRM_USER_ASSIGNED_TO_MODULE', 'CRM_USER'),
          ('CRM_USER_MEMBERSHIP_REMOVED', 'CRM_USER'),
          ('CRM_USER_ACCESS_GRANTED', 'CRM_USER'),
          ('CRM_USER_ACCESS_REVOKED', 'CRM_USER'),
          ('CRM_USER_ROLE_CHANGED', 'CRM_USER'),
          ('CRM_CATALOGUE_CATEGORY_CREATED', 'SERVICE_CATEGORY'),
          ('CRM_CATALOGUE_CATEGORY_UPDATED', 'SERVICE_CATEGORY'),
          ('CRM_CATALOGUE_CATEGORY_DELETED', 'SERVICE_CATEGORY'),
          ('CRM_CATALOGUE_CATEGORY_RESTORED', 'SERVICE_CATEGORY'),
          ('CRM_CATALOGUE_BILLING_UNIT_CREATED', 'BILLING_UNIT'),
          ('CRM_CATALOGUE_BILLING_UNIT_UPDATED', 'BILLING_UNIT'),
          ('CRM_CATALOGUE_REPORTING_UNIT_CREATED', 'REPORTING_UNIT'),
          ('CRM_CATALOGUE_REPORTING_UNIT_UPDATED', 'REPORTING_UNIT'),
          ('CRM_CATALOGUE_SAMPLE_TYPE_CREATED', 'SAMPLE_TYPE'),
          ('CRM_CATALOGUE_SAMPLE_TYPE_UPDATED', 'SAMPLE_TYPE'),
          ('CRM_CATALOGUE_TESTING_METHOD_CREATED', 'TESTING_METHOD'),
          ('CRM_CATALOGUE_TESTING_METHOD_UPDATED', 'TESTING_METHOD'),
          ('CRM_CATALOGUE_CURRENCY_CREATED', 'CURRENCY'),
          ('CRM_CATALOGUE_CURRENCY_UPDATED', 'CURRENCY'),
          ('CRM_CATALOGUE_TAX_CONFIG_CREATED', 'TAX_CONFIGURATION'),
          ('CRM_CATALOGUE_TAX_CONFIG_UPDATED', 'TAX_CONFIGURATION'),
          ('CRM_CATALOGUE_SERVICE_CREATED', 'SERVICE'),
          ('CRM_CATALOGUE_SERVICE_UPDATED', 'SERVICE'),
          ('CRM_CATALOGUE_SERVICE_DELETED', 'SERVICE'),
          ('CRM_CATALOGUE_PACKAGE_CREATED', 'PACKAGE'),
          ('CRM_CATALOGUE_PACKAGE_UPDATED', 'PACKAGE'),
          ('CRM_CATALOGUE_PACKAGE_VERSION_CREATED', 'PACKAGE_VERSION')
  )
  UPDATE audit_logs AS a
  SET application = 'CRM'
  FROM verified_crm_audit_map AS m
  WHERE (a.application IS NULL OR TRIM(a.application) = '' OR UPPER(a.application) = 'BREAKFAST')
    AND a.action = m.action
    AND a.entity_type = m.entity_type;
  ```
- **Step 2C — Install PostgreSQL Append-Only Trigger (AFTER Backfill Completes):**
  ```sql
  CREATE OR REPLACE FUNCTION prevent_audit_log_mutation()
  RETURNS TRIGGER AS $$
  BEGIN
      RAISE EXCEPTION 'audit_logs is append-only; % prohibited on id=%', TG_OP, OLD.id
          USING ERRCODE = '42501';
  END;
  $$ LANGUAGE plpgsql;

  CREATE TRIGGER trg_audit_logs_append_only
  BEFORE UPDATE OR DELETE ON audit_logs
  FOR EACH ROW EXECUTE FUNCTION prevent_audit_log_mutation();
  ```

### Migration 3 (`d3e4f5a6b7c8`, `down_revision = 'c2d3e4f5a6b7'`): Quotation Lifecycle, Snapshots & Idempotency

- **Scope (`crm_opportunity_quotations` & `crm_opportunity_quotation_items`):**
  - Add columns on `crm_opportunity_quotations`: `reference_name VARCHAR(255)`, `parent_version_id VARCHAR(36)` (FK + `ix_opp_quote_parent_ver`), `selected_address_type VARCHAR(20) NOT NULL DEFAULT 'BILLING'` (`ck_opp_quote_addr_type`), `address_snapshot JSON`, `kind_attention_title VARCHAR(10)` (`ck_opp_quote_kind_attn_title`), `kind_attention_name VARCHAR(255)`, `activated_at`, `activated_by_id`, `deactivated_at`, `deactivated_by_id`, `deactivation_reason`, `activation_idempotency_key VARCHAR(100)`.
  - Ensure `is_active` defaults to `false` for new Draft inserts.
  - Extend `crm_opportunity_quotation_items`: `sr_no INTEGER NOT NULL DEFAULT 1`, `notes TEXT`, alter `quantity` to `NUMERIC(18, 4)` (`ck_quotation_item_qty_pos`).
  - Backfill `reference_name = COALESCE(reference_name, title)` and normalize pre-existing statuses safely without modifying historical totals.
  - Create indexes/constraints: `uq_crm_opp_quotations_opp_rev`, partial UK `uq_crm_opp_one_active_quotation ON crm_opportunity_quotations (opportunity_id) WHERE is_active = true`, partial UK `uq_opp_quote_activation_idem ON crm_opportunity_quotations (activation_idempotency_key) WHERE activation_idempotency_key IS NOT NULL`.

### Migration 4 (`e4f5a6b7c8d9`, `down_revision = 'd3e4f5a6b7c8'`): Legacy-Safe PI Schema, `is_active DEFAULT false` & Immutability Triggers

- **Step 4A — Alter `crm_proforma_invoices` & Extend `crm_proforma_invoice_revisions`:**
  - Make `quotation_id` nullable (`ALTER COLUMN quotation_id DROP NOT NULL` + FK `ON DELETE RESTRICT`) and alter `opportunity_id` & `account_id` FKs on `crm_proforma_invoices` to `ON DELETE RESTRICT` so referenced quotations, Opportunities, and Accounts cannot be deleted while preserving nullable `quotation_id` for standalone `'LEGACY'` PIs (rendered from stored snapshots).
  - Add `is_active BOOLEAN NOT NULL DEFAULT false`, `lifecycle_origin VARCHAR(30) NULL`, `issued_at DATETIME NULL`, `deactivated_at DATETIME NULL`, `deactivated_by_id VARCHAR(36) NULL`.
  - Add `reference_name`, `kind_attention_title`, `kind_attention_name`, `address_snapshot`, `discount_amount NUMERIC(18, 4) NOT NULL DEFAULT 0.0`, `financial_snapshot JSON` to `crm_proforma_invoice_revisions`.
- **Step 4B — Deterministic Legacy Backfill:**
  ```sql
  UPDATE crm_proforma_invoices
  SET lifecycle_origin = 'LEGACY',
      is_active = false,
      issued_at = COALESCE(issued_at, created_at)
  WHERE lifecycle_origin IS NULL;

  WITH ranked AS (
      SELECT id,
             ROW_NUMBER() OVER (
                 PARTITION BY opportunity_id
                 ORDER BY issued_at DESC, created_at DESC, id DESC
             ) AS rn
      FROM crm_proforma_invoices
      WHERE status = 'Issued'
  )
  UPDATE crm_proforma_invoices AS pi
  SET is_active = true
  FROM ranked
  WHERE pi.id = ranked.id AND ranked.rn = 1;

  ALTER TABLE crm_proforma_invoices ALTER COLUMN lifecycle_origin SET NOT NULL;
  ALTER TABLE crm_proforma_invoices ALTER COLUMN lifecycle_origin SET DEFAULT 'ACTIVATION';
  ALTER TABLE crm_proforma_invoices ALTER COLUMN issued_at SET NOT NULL;
  ALTER TABLE crm_proforma_invoices ADD CONSTRAINT ck_crm_pi_lifecycle_origin
      CHECK (lifecycle_origin IN ('LEGACY', 'ACTIVATION'));
  ALTER TABLE crm_proforma_invoices ADD CONSTRAINT ck_crm_pi_activation_has_quote
      CHECK (lifecycle_origin <> 'ACTIVATION' OR quotation_id IS NOT NULL);
  ```
- **Step 4C — Partial Unique Indexes:**
  ```sql
  CREATE UNIQUE INDEX uq_crm_pi_quotation_id_activation
      ON crm_proforma_invoices (quotation_id)
      WHERE lifecycle_origin = 'ACTIVATION';

  CREATE UNIQUE INDEX uq_crm_pi_one_active_per_opp
      ON crm_proforma_invoices (opportunity_id)
      WHERE is_active = true;
  ```
- **Step 4D — Install PostgreSQL Immutability Triggers:**
  - `trg_pi_master_immutable` (`BEFORE UPDATE OR DELETE ON crm_proforma_invoices`)
  - `trg_pi_revision_immutable` (`BEFORE UPDATE OR DELETE ON crm_proforma_invoice_revisions`)
  - `trg_pi_item_immutable` (`BEFORE UPDATE OR DELETE ON crm_proforma_invoice_items`)
  - `trg_quotation_immutable` (`BEFORE UPDATE OR DELETE ON crm_opportunity_quotations`)
  - `trg_quotation_item_immutable` (`BEFORE INSERT OR UPDATE OR DELETE ON crm_opportunity_quotation_items` when parent `status <> 'Draft'`)

---

## 3. Production Rollback & Recovery Strategy (Data-Safe)

- **Prohibited in Production:** Destructive `alembic downgrade` operations issuing `DROP COLUMN` or `DROP TABLE` against populated live tables.
- **Pre-Deploy Gate:** Capture verified PostgreSQL snapshot + WAL/PITR point `T0` and test Migrations 1–4 against an anonymized staging clone first.
- **Approved Recovery:** Code-only rollback on compatible additive schema (with targeted trigger drop migration if needed), automatic PostgreSQL DDL rollback on SQL failure, forward-fix or PITR `T0` restore for post-cutover anomalies, and local/CI ephemeral downgrade only.
