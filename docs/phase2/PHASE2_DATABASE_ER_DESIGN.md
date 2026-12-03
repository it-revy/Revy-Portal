# REVY CRM — Phase 2 Database Architecture & ER Design

> **Phase:** Phase 2 — Design Only  
> **Alembic Linear Chain:** `a4b5c6d7e8f9` (current head) → `b1c2d3e4f5a6` → `c2d3e4f5a6b7` → `d3e4f5a6b7c8` → `e4f5a6b7c8d9`  
> **Target Engine:** PostgreSQL (Production/Staging) with SQLite Test Parity

---

## 1. Proposed Entity-Relationship Diagram

```mermaid
erDiagram
    accounts ||--o{ accounts : "parent_account_id"
    accounts ||--o{ contacts : "account_id"
    accounts ||--o{ leads : "account_id"
    accounts ||--o{ crm_opportunities : "account_id"
    accounts ||--o{ crm_proforma_invoices : "account_id"

    crm_opportunities ||--o{ crm_opportunity_quotations : "opportunity_id"
    crm_opportunities ||--o{ crm_proforma_invoices : "opportunity_id"
    crm_opportunities ||--o{ crm_opportunity_stage_history : "opportunity_id"

    crm_opportunity_quotations ||--o{ crm_opportunity_quotations : "parent_version_id"
    crm_opportunity_quotations ||--o{ crm_opportunity_quotation_items : "quotation_id"
    crm_opportunity_quotations ||--o| crm_proforma_invoices : "quotation_id (1:0..1 for ACTIVATION; N for LEGACY)"

    crm_services ||--o{ crm_opportunity_quotation_items : "service_id"
    crm_tax_configurations ||--o{ crm_opportunity_quotations : "tax_configuration_id"
    crm_tax_configurations ||--o{ crm_proforma_invoice_revisions : "tax_configuration_id"

    crm_proforma_invoices ||--o{ crm_proforma_invoice_revisions : "proforma_invoice_id"
    crm_proforma_invoice_revisions ||--o{ crm_proforma_invoice_items : "revision_id"

    accounts {
        varchar id PK
        varchar account_id UK
        varchar parent_account_id FK
        varchar office_plot_number
        varchar street_address
        varchar city
        varchar state
        varchar pin_code
        varchar country
        varchar billing_office_plot_number
        varchar billing_street_address
        varchar billing_city
        varchar billing_state
        varchar billing_pin_code
        varchar billing_country
        varchar shipping_office_plot_number
        varchar shipping_street_address
        varchar shipping_city
        varchar shipping_state
        varchar shipping_pin_code
        varchar shipping_country
        varchar address_reconciliation_status
        text address_reconciliation_notes
        text address "LEGACY PRESERVED"
        text billing_address "LEGACY PRESERVED"
        text shipping_address "LEGACY PRESERVED"
    }

    crm_opportunity_quotations {
        varchar id PK
        varchar quotation_number "QT-00025"
        varchar opportunity_id FK
        int revision_number "1, 2, 3..."
        varchar version "V1, V2, V3..."
        varchar parent_version_id FK "Lineage"
        bool is_active "DEFAULT false; Partial UK per opp where true"
        varchar status "Draft | Activated | Deactivated"
        varchar reference_name "Editable Quotation Ref Name"
        varchar selected_address_type "BILLING | SHIPPING"
        json address_snapshot "Immutable once Activated"
        varchar kind_attention_title "Dr. | Mr. | Mrs. | Miss."
        varchar kind_attention_name
        datetime activated_at
        varchar activated_by_id FK
        datetime deactivated_at
        varchar deactivated_by_id FK
        text deactivation_reason
        varchar activation_idempotency_key UK
    }

    crm_proforma_invoices {
        varchar id PK
        varchar pi_number UK "REVY/PI/2026-27/0001"
        varchar opportunity_id FK
        varchar quotation_id FK "Nullable for LEGACY; Mandatory + Partial UK for ACTIVATION"
        varchar account_id FK
        int current_revision_number
        varchar financial_year
        varchar status "Issued (historic state retained)"
        bool is_active "DEFAULT false; Partial UK per opp where true"
        varchar lifecycle_origin "LEGACY | ACTIVATION"
        datetime issued_at
        datetime deactivated_at
        varchar deactivated_by_id FK
    }

    audit_logs {
        varchar id PK
        varchar audit_id UK
        varchar application "CRM | BREAKFAST | PLATFORM"
        varchar action
        varchar actor_user_id
        varchar entity_type
        varchar target_record_id
        varchar version_reference
        text reason
        json before_state
        json after_state
        datetime timestamp
    }
```

---

## 2. Detailed Table & Column Specifications

### 2.1 `accounts` (Extend Existing Table — Hybrid Legacy + Structured Addresses)

Existing columns preserved untouched: `id`, `account_id`, `customer_id`, `name`, `industry`, `website`, `phone`, `email`, `address` (`TEXT`), `site_name`, `business_area`, `country`, `state`, `city`, `billing_address` (`TEXT`), `shipping_address` (`TEXT`), `gst_number`, `pan_number`, `parent_account_id`, `created_by_id`, `updated_by_id`, `is_active`, `created_at`, `updated_at`.

> Existing `city`, `state`, `country` columns on `accounts` represent **Office (Primary) Address** City, State, and Country and are reused directly (zero duplicate columns).

| Column Name | Data Type | Nullable | Default | Constraint / Index | Purpose & Migration Impact |
|---|---|---|---|---|---|
| `office_plot_number` | `VARCHAR(100)` | Yes | `NULL` | — | Office / Plot Number for Primary (Office) Address |
| `street_address` | `VARCHAR(255)` | Yes | `NULL` | — | Street Address for Primary (Office) Address |
| `pin_code` | `VARCHAR(20)` | Yes | `NULL` | `ix_accounts_pin_code` | Primary PIN Code (string preserving leading zeros e.g. `"001234"`) |
| `billing_office_plot_number` | `VARCHAR(100)` | Yes | `NULL` | — | Billing Address Office / Plot Number |
| `billing_street_address` | `VARCHAR(255)` | Yes | `NULL` | — | Billing Address Street Address |
| `billing_city` | `VARCHAR(100)` | Yes | `NULL` | — | Billing Address City |
| `billing_state` | `VARCHAR(100)` | Yes | `NULL` | — | Billing Address State |
| `billing_pin_code` | `VARCHAR(20)` | Yes | `NULL` | — | Billing Address PIN Code (string) |
| `billing_country` | `VARCHAR(100)` | Yes | `NULL` | — | Billing Address Country |
| `shipping_office_plot_number` | `VARCHAR(100)` | Yes | `NULL` | — | Shipping Address Office / Plot Number |
| `shipping_street_address` | `VARCHAR(255)` | Yes | `NULL` | — | Shipping Address Street Address |
| `shipping_city` | `VARCHAR(100)` | Yes | `NULL` | — | Shipping Address City |
| `shipping_state` | `VARCHAR(100)` | Yes | `NULL` | — | Shipping Address State |
| `shipping_pin_code` | `VARCHAR(20)` | Yes | `NULL` | — | Shipping Address PIN Code (string) |
| `shipping_country` | `VARCHAR(100)` | Yes | `NULL` | — | Shipping Address Country |
| `address_reconciliation_status` | `VARCHAR(30)` | No | `'NOT_REVIEWED'` | `ck_accounts_addr_recon_status`, `ix_accounts_addr_recon_status` | `'NOT_REVIEWED'` (default), `'PARTIALLY_RECONCILED'`, `'VERIFIED'` — never auto-promote legacy Accounts to `'VERIFIED'`; legacy text fields preserved 100% |
| `address_reconciliation_notes` | `TEXT` | Yes | `NULL` | — | Lists legacy unstructured address fields needing manual verification |
| `address_reconciled_at` | `DATETIME` | Yes | `NULL` | — | Timestamp of manual reconciliation |
| `address_reconciled_by_id` | `VARCHAR(36)` | Yes | `NULL` | FK -> `users.id` (`SET NULL`) | Actor who confirmed reconciliation |

**Constraints on `accounts`:**
- `ck_accounts_no_self_parent`: `CHECK (parent_account_id IS NULL OR parent_account_id <> id)`
- `ck_accounts_addr_recon_status`: `CHECK (address_reconciliation_status IN ('NOT_REVIEWED', 'PARTIALLY_RECONCILED', 'VERIFIED'))`

---

### 2.2 `crm_opportunity_quotations` (Extend Existing Table)

Existing columns preserved: `id`, `quotation_number`, `opportunity_id`, `revision_number`, `version`, `is_active`, `title`, `status`, `amount`, `subtotal`, `tax_type`, `tax_configuration_id`, `cgst_amount`, `sgst_amount`, `igst_amount`, `total_tax`, `discount_amount`, `currency`, `quotation_date`, `valid_until_date`, `terms_and_conditions`, `notes`, `rejection_reason`, `file_id`, `document_name`, `approved_by_id`, `approved_at`, `sent_method`, `sent_to`, `sent_at`, `sent_by_id`, `sending_evidence`, `created_by_id`, `updated_by_id`, `created_at`, `updated_at`.

| Column Name | Data Type | Nullable | Default | Constraint / Index | Purpose & Migration Impact |
|---|---|---|---|---|---|
| `reference_name` | `VARCHAR(255)` | Yes | `NULL` | — | Editable Quotation Reference Name (independent of `crm_opportunities.name`); backfilled from `title` |
| `parent_version_id` | `VARCHAR(36)` | Yes | `NULL` | FK -> `crm_opportunity_quotations.id` (`SET NULL`), `ix_opp_quote_parent_ver` | Tracks exact source version when cloning a new version (`V2` from `V1`, etc.) |
| `selected_address_type` | `VARCHAR(20)` | No | `'BILLING'` | `ck_opp_quote_addr_type` (`IN ('BILLING', 'SHIPPING')`) | Selected Account address type at creation |
| `address_snapshot` | `JSON` | Yes | `NULL` | — | Immutable JSON snapshot after activation: `{type, company_name, office_plot_number, street_address, city, state, pin_code, country, gstin}` |
| `kind_attention_title` | `VARCHAR(10)` | Yes | `NULL` | `ck_opp_quote_kind_attn_title` (`IN ('Dr.', 'Mr.', 'Mrs.', 'Miss.')`) | Document-level salutation dropdown |
| `kind_attention_name` | `VARCHAR(255)` | Yes | `NULL` | — | Document-level Kind Attention person name |
| `activated_at` | `DATETIME` | Yes | `NULL` | — | Timestamp when quotation was activated |
| `activated_by_id` | `VARCHAR(36)` | Yes | `NULL` | FK -> `users.id` (`SET NULL`) | User who activated the quotation |
| `deactivated_at` | `DATETIME` | Yes | `NULL` | — | Timestamp when quotation was deactivated |
| `deactivated_by_id` | `VARCHAR(36)` | Yes | `NULL` | FK -> `users.id` (`SET NULL`) | User who deactivated the quotation |
| `deactivation_reason` | `TEXT` | Yes | `NULL` | — | Optional/audited reason for deactivation |
| `activation_idempotency_key` | `VARCHAR(100)` | Yes | `NULL` | `uq_opp_quote_activation_idem` (Partial UK `WHERE activation_idempotency_key IS NOT NULL`) | Prevents duplicate PI creation on repeated activation requests |

**Indexes & Constraints on `crm_opportunity_quotations`:**
- Existing: `uq_crm_opportunity_quotations_num_rev` on `(quotation_number, revision_number)` — **retained**.
- **New:** `uq_crm_opp_quotations_opp_rev` (`UNIQUE (opportunity_id, revision_number)`).
- **New Partial Unique Index:** `uq_crm_opp_one_active_quotation` on `crm_opportunity_quotations (opportunity_id) WHERE is_active = true` (SQLite: `WHERE is_active = 1`).
- **Immutability Trigger (`trg_quotation_immutable`) + ORM Hook:** Once `status IN ('Activated', 'Deactivated')`, commercial/snapshot columns (`quotation_number`, `opportunity_id`, `revision_number`, `reference_name`, `selected_address_type`, `address_snapshot`, `kind_attention_title`, `kind_attention_name`, `subtotal`, `discount_amount`, `tax_type`, `tax_configuration_id`, `cgst_amount`, `sgst_amount`, `igst_amount`, `total_tax`, `amount`, `currency`, `activation_idempotency_key`) are immutable; `DELETE` is blocked; only `is_active` (`true -> false`), `status` (`Activated -> Deactivated`), `deactivated_at`, `deactivated_by_id`, `deactivation_reason`, `updated_at`, `updated_by_id` may transition on explicit deactivation.

---

### 2.3 `crm_opportunity_quotation_items` (Extend Existing Table)

| Column Name / Change | Data Type | Nullable | Default | Constraint / Index | Purpose & Migration Impact |
|---|---|---|---|---|---|
| `sr_no` | `INTEGER` | No | `1` | — | Explicit line display order preserved across versions and PI generation |
| `quantity` (alter) | `NUMERIC(18, 4)` | No | `1` | `ck_quotation_item_qty_pos` (`quantity > 0`) | Matches `ProformaInvoiceItem.quantity` (`Numeric(18, 4)`) |
| `notes` | `TEXT` | Yes | `NULL` | — | Optional line item notes carried into PI |

> Line items belonging to an `Activated` or `Deactivated` quotation are **immutable** (`trg_quotation_item_immutable` + ORM `before_flush`).

---

### 2.4 `crm_proforma_invoices` & `crm_proforma_invoice_revisions` (Legacy-Compatible `DEC-02`, Corrections 1, 3, 7)

**Changes to `crm_proforma_invoices`:**

| Column Name | Data Type | Nullable | Default | Constraint / Index | Purpose & Migration Impact |
|---|---|---|---|---|---|
| `quotation_id` (alter + partial UK) | `VARCHAR(36)` | **Yes** | `NULL` | FK -> `crm_opportunity_quotations.id` (`ON DELETE RESTRICT`), Check `ck_crm_pi_activation_has_quote`, Partial UK `uq_crm_pi_quotation_id_activation` (`UNIQUE (quotation_id) WHERE lifecycle_origin = 'ACTIVATION'`) | **Correction 1 + Historical Retention:** Nullable in DB so pre-existing standalone legacy PIs (`quotation_id IS NULL`) survive cleanly and render from stored snapshots; `ON DELETE RESTRICT` prevents deletion of referenced quotations; `ACTIVATION` rows require non-null `quotation_id` and strict 1:1 uniqueness |
| `opportunity_id` & `account_id` (FK updates) | `VARCHAR(36)` | No | — | FK -> `crm_opportunities.id` (`ON DELETE RESTRICT`), FK -> `accounts.id` (`ON DELETE RESTRICT`) | Prevents cascading loss of historical PIs across Account or Opportunity deletes; historical PI rendering reads frozen revision/address/financial snapshots |
| `is_active` | `BOOLEAN` | No | **`false`** | `ix_crm_pi_is_active`, Partial UK `uq_crm_pi_one_active_per_opp` (`WHERE is_active = true`) | **Correction 7:** Safe `DEFAULT false`; explicit quotation activation sets `is_active = true`; deterministic Migration 4 backfill promotes at most 1 issued PI per `opportunity_id` |
| `lifecycle_origin` | `VARCHAR(30)` | No | `'ACTIVATION'` | `ck_crm_pi_lifecycle_origin` (`IN ('LEGACY', 'ACTIVATION')`), `ix_crm_pi_origin` | Migration 4 backfills all pre-existing rows as `'LEGACY'`; post-Phase 3 activations always insert `'ACTIVATION'` |
| `issued_at` | `DATETIME` | No | `created_at` | `ix_crm_pi_issued_at` | Explicit issue timestamp |
| `deactivated_at` | `DATETIME` | Yes | `NULL` | — | Set when corresponding quotation/PI is deactivated |
| `deactivated_by_id` | `VARCHAR(36)` | Yes | `NULL` | FK -> `users.id` (`SET NULL`) | Actor who triggered deactivation |

**PostgreSQL PI Master Immutability (`trg_pi_master_immutable` — Correction 3):**
- `BEFORE UPDATE OR DELETE ON crm_proforma_invoices` unconditionally blocks `DELETE` (`SQLSTATE 42501`) and blocks any `UPDATE` touching `id`, `pi_number`, `opportunity_id`, `quotation_id`, `account_id`, `current_revision_number`, `financial_year`, `status`, `lifecycle_origin`, `issued_at`, `created_by_id`, or `created_at`.
- Permits **only** the controlled deactivation transition (`OLD.is_active = true AND NEW.is_active = false`, updating `is_active`, `deactivated_at`, `deactivated_by_id`, `updated_at`), leaving `status = 'Issued'` untouched.

**Changes to `crm_proforma_invoice_revisions`:**
- Existing table and rows are **100% preserved**.
- **New columns:** `reference_name` (`VARCHAR(255)`), `kind_attention_title` (`VARCHAR(10)`), `kind_attention_name` (`VARCHAR(255)`), `address_snapshot` (`JSON`), `discount_amount` (`NUMERIC(18, 4)`, non-null, default `0.0`), `financial_snapshot` (`JSON` — stores applied `TaxConfiguration` id/code/name, component rates, currency code & symbol, rounding mode `ROUND_HALF_UP`, `confirmStateMismatch` flag, and line summary).
- **Immutability Enforcement:** `crm_proforma_invoice_revisions` (`trg_pi_revision_immutable`) and `crm_proforma_invoice_items` (`trg_pi_item_immutable`) are strictly append-only (`BEFORE UPDATE OR DELETE` raises `42501`, backed by SQLAlchemy `before_flush`).

---

### 2.5 `audit_logs` (Extend Existing Table — Append-Only Enforcement)

| Column Name | Data Type | Nullable | Default | Constraint / Index | Purpose & Migration Impact |
|---|---|---|---|---|---|
| `actor_user_id` | `VARCHAR(36)` | Yes | `NULL` | `ix_audit_logs_actor_user_id` | Canonical `users.id` UUID |
| `entity_type` | `VARCHAR(60)` | Yes | `NULL` | `ix_audit_logs_entity_type` | `'ACCOUNT'`, `'CONTACT'`, `'LEAD'`, `'OPPORTUNITY'`, `'QUOTATION'`, `'PROFORMA_INVOICE'`, `'SECURITY'`, etc. |
| `version_reference` | `VARCHAR(100)` | Yes | `NULL` | `ix_audit_logs_version_ref` | e.g. `'QT-00025 V3'`, `'REVY/PI/2026-27/0012'` |
| `reason` | `TEXT` | Yes | `NULL` | — | Deactivation reason, tax mismatch confirmation note, permission failure detail |
| Index `ix_audit_logs_application_ts` | `(application, timestamp)` | — | — | Composite Index | Fast CRM-only (`application = 'CRM'`) paginated audit queries |

**Append-Only Protection:**
- **PostgreSQL Trigger (`trg_audit_logs_append_only`):** `BEFORE UPDATE OR DELETE ON audit_logs FOR EACH ROW EXECUTE FUNCTION prevent_audit_log_mutation();` (installed *after* the Migration 2 strict paired `(action, entity_type)` historical classification backfill).
- **SQLAlchemy Event Hook:** `before_flush` listener rejects any dirty/deleted `AuditLog` instance (`PermissionDeniedError`).
