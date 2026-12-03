# PHASE 2: QUOTATION & PROFORMA INVOICE LIFECYCLE DESIGN

**Document ID:** `PHASE2_QUOTATION_PI_LIFECYCLE.md`  
**Phase:** Phase 2 — Technical Architecture & Implementation Design (Design Only)  
**Status:** Final Phase 2 Revision — All 9 Architecture Review Corrections Applied  
**Approved Decisions Incorporated:** `DEC-01`–`DEC-07`, `BR-001`–`BR-005`, `UQ-01`–`UQ-03`

---

## 1. Executive Summary & Core Invariants

The REVY CRM commercial document lifecycle governs **Quotation Versions** (`crm_opportunity_quotations`) and **Proforma Invoices** (`crm_proforma_invoices` + `crm_proforma_invoice_revisions` + `crm_proforma_invoice_items`) for an Opportunity.

### Non-Negotiable Lifecycle Invariants

1. **One Quotation Family per Opportunity (`DEC-01`):**
   - Each Opportunity receives at most one base quotation number (`QT-00025`, assigned via `CrmSequence` and stored in `crm_opportunity_quotations.quotation_number`).
   - Subsequent edits or new versions increment `revision_number` sequentially (`1, 2, 3...`, rendered as `QT-00025 V1`, `QT-00025 V2`, `QT-00025 V3`).
   - Multiple `Draft` versions may coexist concurrently. Version numbers are monotonically increasing per Opportunity and **never reused** (`uq_crm_opportunity_quotations_num_rev`, `uq_crm_opp_quotations_opp_rev`).

2. **Explicit Conflict Resolution Before Replacement Activation (`DEC-06`, Correction 2):**
   - Activating a `Draft` when another quotation on the Opportunity is already active (`is_active = true`) or an active PI exists **never auto-deactivates silently**.
   - `/activate` returns **`409 ACTIVE_QUOTATION_EXISTS`** containing nullable active-quotation metadata (`activeQuotationId`, `activeQuotationNumber`, `activeVersion` — `string | null`), nullable active PI metadata (`activePiId`, `activePiNumber`, `activePiStatus`, `activePiLifecycleOrigin` — `string | null`), and `resolutionMode` (`"DEACTIVATE_QUOTATION"` or `"ADMIN_RECONCILE_ORPHANED_PI"`), logs `CRM_QUOTATION_ACTIVATION_CONFLICT`, and makes zero state changes across three conflict cases:
     1. **Active Quotation + Active PI (`activeQuotationId != null`, `activePiId != null`, `resolutionMode = "DEACTIVATE_QUOTATION"`):** Both sets of metadata are populated; client executes explicit two-transaction replacement (`/deactivate` then `/activate`).
     2. **Active Quotation WITHOUT Active PI (`activeQuotationId != null`, `activePiId == null`, `resolutionMode = "DEACTIVATE_QUOTATION"`):** Active quotation fields are populated and all four `activePi*` fields are `null`; client executes explicit two-transaction replacement (`/deactivate` then `/activate`).
     3. **Orphaned / Legacy Active PI WITHOUT Active Quotation (`activeQuotationId == null`, `activePiId != null`, `resolutionMode = "ADMIN_RECONCILE_ORPHANED_PI"`):** All three `activeQuotation*` fields are `null` and all four `activePi*` fields are populated. The client **must never** call `POST /crm/quotations/{id}/deactivate` with a missing/`null` quotation ID; instead, a `CRM_ADMIN` executes `POST /crm/proforma-invoices/{activePiId}/reconcile-deactivate` with a mandatory `reason` (setting `pi.is_active = false`, retaining `status = 'Issued'`, and logging `CRM_ORPHANED_PI_RECONCILED_DEACTIVATED`) before retrying `/activate`.

3. **One Activation-Origin PI per Quotation Version (`DEC-02`, Correction 1 & Correction 7):**
   - Every committed activation invokes `FinancialCalculator`, transitions `Draft → Activated` (`is_active = true`), and issues a **brand-new** Proforma Invoice (`REVY/PI/{FY}/{0001}` per `UQ-01`) with `lifecycle_origin = 'ACTIVATION'`, `quotation_id = quotation.id` (mandatory via `ck_crm_pi_activation_has_quote`), `status = 'Issued'`, and `is_active = true` (overriding table `DEFAULT false`).
   - Pre-existing production PIs — including **standalone legacy PIs with `quotation_id IS NULL`** and historical quotations linked to multiple PIs — are tagged `lifecycle_origin = 'LEGACY'` in Migration 4 so nothing is deleted, unlinked, or aborted.

4. **Strict Post-Activation & PI Master/Revision Immutability (Correction 3 & Correction 5):**
   - Once a quotation leaves `Draft` (`Activated` or `Deactivated`), its commercial columns, line items, and snapshots are permanently read-only (`409 QUOTATION_IMMUTABLE`, ORM `before_flush`, PostgreSQL `trg_quotation_immutable` & `trg_quotation_item_immutable`).
   - `crm_proforma_invoices` master financial and relationship fields are protected at DB level by `trg_pi_master_immutable`, `crm_proforma_invoice_revisions` by `trg_pi_revision_immutable`, and `crm_proforma_invoice_items` by `trg_pi_item_immutable`.

---

## 2. Quotation Version State Machine (`DEC-01`, `DEC-05`, `DEC-06`)

### 2.1 Allowed Statuses

| Status | `is_active` | Editable? | Financial Totals Computed? | Linked Active PI? |
|---|---|---|---|---|
| `Draft` | `false` (`DEFAULT false`) | Yes (only while `Draft`) | No (zero GST/discount calculation in Draft) | No |
| `Activated` | `true` | **No (Immutable)** | Yes (frozen at activation) | Yes (`is_active = true`) |
| `Deactivated` | `false` | **No (Immutable)** | Yes (frozen at prior activation) | Historical `Issued` PI (`is_active = false`) |

### 2.2 State Transitions (Two-Step Replacement Sequence)

```
   [ Draft V1 ] --(Activate)--> [ Activated V1 ] + [ PI #1: Issued, is_active=true ]
                                       |
   New [ Draft V2 ] exists             |  User tries Activate V2 -> 409 ACTIVE_QUOTATION_EXISTS
                                       v
                         User Confirms & Calls /deactivate (Txn 1: Audit Deactivated)
                                       |
                                       v
                         [ Deactivated V1 ] + [ PI #1: Issued, is_active=false ]
                                       |
                         Client Calls /activate on V2 (Txn 2: Audit Activated)
                                       v
                         [ Activated V2 ] + [ PI #2: Issued, is_active=true ]
```

---

## 3. Proforma Invoice Lifecycle & Legacy Compatibility (`DEC-02`, Corrections 1 & 7, `UQ-01`, `UQ-03`)

- **PI Format (`UQ-01`):** `REVY/PI/{FY}/{0001}` (`ProformaInvoiceService.get_next_pi_number()`), allocated **only** inside a committed activation transaction after all validation and conflict checks succeed.
- **`quotation_id` Nullability & `lifecycle_origin`:**
  - `quotation_id` is nullable on `crm_proforma_invoices` to preserve pre-existing standalone `'LEGACY'` PIs (`quotation_id IS NULL`).
  - `ck_crm_pi_activation_has_quote` enforces `quotation_id IS NOT NULL` whenever `lifecycle_origin = 'ACTIVATION'`.
  - Partial UK `uq_crm_pi_quotation_id_activation` enforces unique `(quotation_id)` strictly `WHERE lifecycle_origin = 'ACTIVATION'`.
- **`is_active` Default (`DEFAULT false`) & Deterministic Backfill:**
  - New `crm_proforma_invoices` rows default to `is_active = false`; explicit activation explicitly writes `is_active = true`.
  - Migration 4 sets `lifecycle_origin = 'LEGACY'` and `is_active = false` on all existing rows, then deterministically sets `is_active = true` on at most **one** issued PI per `opportunity_id` (`ORDER BY issued_at DESC, created_at DESC, id DESC`).
- **Deactivation Reason (`UQ-03`):** Optional on `/deactivate`; stored verbatim when provided, defaulting to `"Deactivated by user"` in `deactivation_reason` and `audit_logs.reason` when omitted.

---

## 4. Activation Idempotency, Tax Validation & Currency Rules (Correction 6, `UQ-02`)

### 4.1 Idempotency Contract
- `activation_idempotency_key` (`VARCHAR(100)`, partial UK `uq_opp_quote_activation_idem`):
  - Same `Activated` quote + matching key -> `200 OK` (`idempotentReplay: true`), zero sequence increment, zero duplicate audit rows.
  - Same `Activated` quote + missing/different key -> `409 QUOTATION_ALREADY_ACTIVATED`.
  - Key already assigned to a different quote -> `409 IDEMPOTENCY_KEY_REUSED`.
  - `Draft` quote colliding with an active quotation and/or active PI (`is_active = true`) -> **`409 ACTIVE_QUOTATION_EXISTS`** (explicitly nullable `activeQuotation*` fields and explicitly nullable `activePiId`/`activePiNumber`/`activePiStatus`/`activePiLifecycleOrigin` fields matching the conflict scenario plus `resolutionMode`; never silently deactivates and never calls `/deactivate` with a missing quotation ID).

### 4.2 Tax Configuration, State Mismatch & Currency Rules (`UQ-02`)
- **Omitted `taxConfigurationId`:** Look up active `TaxConfiguration` rows (`is_active == true AND tax_type == request.taxType`):
  - If `0` active matches (for `INTRA_STATE` / `INTER_STATE`) -> `422 TAX_CONFIGURATION_NOT_FOUND`.
  - If `> 1` active matches -> `422 AMBIGUOUS_TAX_CONFIGURATION` (forces explicit user selection).
  - If `EXEMPT` with `0` active `EXEMPT` rows -> permitted only when user explicitly selects `EXEMPT` (`0.00%` all components), never auto-inferred.
- **GSTIN / Address-State Mismatch Check:**
  - Compare `address_snapshot.gstin[:2]` (when present), `address_snapshot.state`, Company GSTIN (`24` = Gujarat), and `request.taxType`.
  - Contradictions (e.g., GSTIN state code != address state, or Gujarat address requesting `INTER_STATE`, or non-Gujarat GSTIN requesting `INTRA_STATE`) reject with **`422 GSTIN_STATE_MISMATCH`** unless explicitly confirmed (`confirmStateMismatch = true` + audit trail).
- **Rate Sign Rules:** `INTRA_STATE` (`CGST > 0`, `SGST > 0`, `IGST == 0`); `INTER_STATE` (`IGST > 0`, `CGST == 0`, `SGST == 0`); `EXEMPT` (all `0`).
- **Currency & Foreign Exchange Rule:** PI inherits `quotation.currency` and `crm_currencies.symbol` (removing hardcoded `"INR"`). **Foreign currencies (`currency != 'INR'`) are NEVER automatically treated as `EXEMPT`.**
- **Discounts & Rounding:** Drafts perform zero discount/GST math (`0.00`); activation reuses `FinancialCalculator` (`ROUND_HALF_UP` to 2 decimals) supporting optional per-line `discountAmount` (`0 <= discount <= gross_line`).

---

## 5. Multi-Layer Immutability & Strict Snapshot Rendering (Corrections 3 & 5)

- **Three Layers:** API (`403`/`409`), SQLAlchemy `before_flush`, and PostgreSQL `BEFORE UPDATE OR DELETE` triggers (`trg_pi_master_immutable`, `trg_pi_revision_immutable`, `trg_pi_item_immutable`, `trg_quotation_immutable`, `trg_quotation_item_immutable`).
- **Strict Snapshot Rendering:** `render_stored_revision_html()` reads **100%** from `ProformaInvoiceRevision` snapshots (`company_snapshot`, `customer_snapshot`, `address_snapshot`, `financial_snapshot`, `terms_snapshot`) and `ProformaInvoiceItem`, with zero queries/fallback to live `Account`, `Service`, or `TaxConfiguration`.
