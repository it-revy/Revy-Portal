# REVY CRM — Phase 2 API Contracts & Route Consolidation

> **Phase:** Phase 2 — Design Only  
> **Mount Prefixes:** `/api/v1/crm/...` and `/api/crm/...` (via `backend/app/main.py`)  
> **Auth:** Bearer JWT (`get_current_user`) + Authoritative CRM RBAC Permission Dependencies

---

## 1. Existing Route Consolidation & Disposition Map

```mermaid
flowchart LR
    subgraph Retired ["Retired / Disabled Routes"]
        R1["catalogue_router: GET/POST /quotations/current & save-current (shadowed duplicate)"]
        R2["router.py: POST /quotations/{qid}/submit, /approve, /share (parallel workflow)"]
        R3["invoice_router: PUT /proforma-invoices/{pi_id} -> HTTP 403 Locked"]
        R4["invoice_router: POST /proforma-invoices/{pi_id}/revisions -> HTTP 403 Disabled"]
        R5["invoice_router: POST /proforma-invoices (standalone) -> HTTP 403 Disabled"]
    end

    subgraph Retained ["Retained / Extended Routes"]
        K1["router.py: /accounts*, /contacts*, /leads*, /opportunities*, /milestones*, /workstreams*"]
        K2["catalogue_router.py: /catalogue/categories*, /services*, /packages*, /masters*"]
        K3["invoice_router.py: GET /proforma-invoices/{pi_id}, /html, /opportunities/{id}/proforma-invoices, /company-settings*"]
    end

    subgraph Unified ["New / Consolidated Commercial Endpoints"]
        U1["GET /crm/commercial/opportunities"]
        U2["GET /crm/opportunities/{opp_id}/quotations"]
        U3["POST /crm/opportunities/{opp_id}/quotations (Create Draft)"]
        U4["PUT /crm/quotations/{quotation_id} (Edit Draft)"]
        U5["POST /crm/quotations/{quotation_id}/versions (Create New Version)"]
        U6["POST /crm/quotations/{quotation_id}/activate (Atomic Activate + Issue PI)"]
        U7["POST /crm/quotations/{quotation_id}/deactivate (Explicit Deactivate)"]
        U8["GET /crm/audit-logs (CRM_ADMIN Only)"]
    end
```

### Backward-Compatibility Policy
- Duplicate handlers `catalogue_router.py:774` and `catalogue_router.py:860` are removed so `router.py` owns all quotation routes cleanly.
- `PUT /crm/proforma-invoices/{pi_id}`, `PATCH /crm/proforma-invoices/{pi_id}`, `DELETE /crm/proforma-invoices/{pi_id}`, `POST /crm/proforma-invoices/{pi_id}/revisions`, and standalone `POST /crm/proforma-invoices` return **HTTP 403 Forbidden** (`DIRECT_PI_MUTATION_DISABLED`) and log `CRM_PI_DIRECT_EDIT_BLOCKED` / `CRM_PI_DIRECT_REVISION_BLOCKED`.
- `GET /crm/collateral` remains read-compatible while `GET /crm/commercial/opportunities` powers the Commercial Workspace.

---

## 2. Account & Parent Account Inheritance Endpoints (`DEC-04` / `BR-001`)

### 2.1 `POST /crm/accounts` & `PUT /crm/accounts/{account_id}`
- **Permission:** `crm.account.create` (`POST`), `crm.account.edit` (`PUT`).
- **Request Schema Extensions (`AccountCreate` / `AccountUpdate`):**
  - `officeAddress`: `{ officePlotNumber, streetAddress, city, state, pinCode, country }`
  - `billingAddressStructured`: `{ officePlotNumber, streetAddress, city, state, pinCode, country }`
  - `shippingAddressStructured`: `{ officePlotNumber, streetAddress, city, state, pinCode, country }`
  - `parentAccountId`: optional UUID or `ACC-xxxxx`
  - `addressSync`: optional boolean (default `false`; requires explicit user confirmation to copy parent structured addresses during Parent replacement/refresh)
  - `reconciliationConfirmed`: optional boolean
- **Unified Parent Account Inheritance Rules (`DEC-04` — Correction 5):**
  1. **Initial Parent Selection** (`parent_account_id` was `NULL`, set on create or first link): Copies Parent's Office, Billing, and Shipping structured fields into **missing (`NULL`/blank) child fields only**; any child field explicitly entered in the request is preserved.
  2. **Parent Replacement** (`parent_account_id` transitions from existing parent `P1` → `P2` or `NULL`) with `addressSync = false` (default): Updates `parent_account_id` only and **preserves all existing child addresses** (`CRM_ACCOUNT_PARENT_CHANGED`).
  3. **Explicit `addressSync = true` Confirmation** (user explicitly confirms address sync when replacing parent or clicking Sync from Parent): Copies structured Office, Billing, and Shipping addresses from the newly selected Parent onto the child Account (never altering `Activated`/`Deactivated` quotations or issued PIs; `Draft` quotations offer optional manual refresh).
- **Concurrent Cycle Guard (Correction 7):**
  - Acquires `SELECT pg_advisory_xact_lock(hashtext('crm_account_hierarchy'));` (PostgreSQL) + ID-sorted `SELECT ... FOR UPDATE` row locks on `{account.id, new_parent_id}` and walks the ancestor chain (`visited` set + `max_depth = 20`) to reject self-parent or concurrent `A↔B` / multi-hop cycles cleanly with **`422 ACCOUNT_HIERARCHY_CYCLE`**.
- **Audit Events:** `CRM_ACCOUNT_CREATED`, `CRM_ACCOUNT_UPDATED`, `CRM_ACCOUNT_PARENT_CHANGED`, `CRM_ACCOUNT_ADDRESS_UPDATED`.

### 2.2 `GET /crm/accounts/reconciliation-queue` & `POST /crm/accounts/{account_id}/reconcile-address`
- **Permission:** `crm.account.edit`.
- **Purpose:** Lists accounts flagged `NOT_REVIEWED` or `PARTIALLY_RECONCILED` and transitions confirmed accounts to `VERIFIED` (preserving legacy text read-only; never automatically promoting legacy records to `VERIFIED`).
- **Audit Event:** `CRM_ACCOUNT_ADDRESS_RECONCILED`.

---

## 3. Commercial Workspace Endpoints

### 3.1 `GET /crm/commercial/opportunities`
- **Permission:** `crm.quotation.view` (`IT_ADMIN`, `DIRECTOR`, `CRM_ADMIN`, `CRM_SALES_MANAGER`, `CRM_SALES_EXECUTIVE`, `CRM_SALES_COORDINATOR`, `CRM_FINANCE_MANAGER`).
- **Query Params:** `tab=quotations|invoices`, `search`, `status` (`Activated|Draft`), `page`, `pageSize`.
- **Behaviour:** Returns **all Opportunities** (including Opportunities with zero quotations), aggregating status cleanly (`Activated` if any quotation has `is_active = true`, else `Draft`).

---

## 4. Quotation Lifecycle Endpoints

### 4.1 `GET /crm/opportunities/{opp_id}/quotations` & `GET /crm/quotations/{quotation_id}`
- **Permission:** `crm.quotation.view`.
- **Purpose:** Lists all historical quotation versions (`V1, V2, ...`) with linked PI metadata (`piId`, `piNumber`, `piIsActive`, `piStatus`, `lifecycleOrigin`) plus full Opportunity context; or retrieves single quotation version details.

### 4.2 `POST /crm/opportunities/{opp_id}/quotations` (Create Draft)
- **Permission:** `crm.quotation.write` (`CRM_ADMIN`, `CRM_SALES_MANAGER`, `CRM_SALES_EXECUTIVE`, `CRM_SALES_COORDINATOR`, plus Global Admins `IT_ADMIN`/`DIRECTOR` via system `*`; `CRM_FINANCE_MANAGER` -> `403`).
- **Validation & Business Rules:**
  - Services-only selector: `items` must reference active `crm_services` (`itemType = 'SERVICE'`); Packages/Add-ons/Custom items rejected with `400`.
  - `quantity > 0`, `unitPrice >= 0`, `kindAttentionTitle` in `['Dr.', 'Mr.', 'Mrs.', 'Miss.']` (if provided).
  - **Zero GST/Tax/Discount calculation (`DEC-03`):** `subtotal = sum(money(qty * rate))`, `discount_amount = 0.00`, `total_tax = 0.00` (uncalculated pre-activation), `amount = subtotal`.
  - Locks parent `Opportunity` (`FOR UPDATE`), assigns Opportunity's `QT-xxxxx` and next sequential `revision_number` (`V1`, `V2`, ...), inserts `Draft` (`is_active = false`).
- **Audit Events:** `CRM_QUOTATION_CREATED`, `CRM_QUOTATION_ITEMS_UPDATED`.

### 4.3 `PUT /crm/quotations/{quotation_id}` (Edit Draft In-Place)
- **Permission:** `crm.quotation.write`.
- **Immutability Guard:** Allowed **only** when `status == 'Draft'` and `is_active == false`. Any attempt on `Activated`, `Deactivated`, or legacy non-Draft records returns **`409 Conflict`** (`QUOTATION_IMMUTABLE`) and logs `CRM_QUOTATION_IMMUTABLE_BLOCKED`.
- **Audit Events:** `CRM_QUOTATION_UPDATED`, `CRM_QUOTATION_ITEMS_UPDATED`.

### 4.4 `POST /crm/quotations/{quotation_id}/versions` (Create New Version)
- **Permission:** `crm.quotation.write`.
- **Behaviour:** Clones items, `referenceName`, `selectedAddressType`, `addressSnapshot`, `kindAttentionTitle`, `kindAttentionName`, `termsAndConditions`, `notes` from any existing version (`Draft`, `Activated`, `Deactivated`) into a new `Draft` version `V{N+1}` with `parent_version_id = quotation.id` under `Opportunity` `FOR UPDATE` lock. Source version remains untouched.
- **Audit Event:** `CRM_QUOTATION_VERSION_CREATED`.

### 4.5 `POST /crm/quotations/{quotation_id}/deactivate` (Explicit Deactivation)
- **Permission:** `crm.quotation.activate` (`CRM_ADMIN`, `CRM_SALES_MANAGER`, `CRM_SALES_EXECUTIVE`, `CRM_SALES_COORDINATOR`, plus Global Admins `IT_ADMIN`/`DIRECTOR` via system `*`; `CRM_FINANCE_MANAGER` -> `403`).
- **Request Schema:** `{ "reason": "Optional deactivation note" }` (`UQ-03`: optional; defaults to `"Deactivated by user"` in `deactivation_reason` and `audit_logs.reason` if omitted).
- **Behaviour:** Requires `quotation.status == 'Activated'` and `quotation.is_active == true` (`409 INVALID_QUOTATION_STATE` otherwise). Sets `quotation.is_active = false`, `quotation.status = 'Deactivated'`, `deactivated_at`, `deactivated_by_id`, `deactivation_reason`, and marks its linked `ProformaInvoice` `is_active = false` (`deactivated_at`, `deactivated_by_id`) while preserving `ProformaInvoice.status = 'Issued'`.
- **Separate Transaction:** Runs in its own committed transaction and emits `CRM_QUOTATION_DEACTIVATED` and `CRM_PROFORMA_INVOICE_DEACTIVATED`.

### 4.6 `POST /crm/quotations/{quotation_id}/activate` (Atomic Activate + Explicit Conflict Guard + Issue PI)
- **Permission:** `crm.quotation.activate` (`CRM_ADMIN`, `CRM_SALES_MANAGER`, `CRM_SALES_EXECUTIVE`, `CRM_SALES_COORDINATOR`, plus Global Admins `IT_ADMIN`/`DIRECTOR` via system `*`; `CRM_FINANCE_MANAGER` -> `403`).
- **Request Schema (`QuotationActivateRequest`):**
  ```json
  {
    "idempotencyKey": "uuid-from-client-click",
    "taxType": "INTRA_STATE",
    "taxConfigurationId": "optional-uuid",
    "confirmStateMismatch": false,
    "piDate": "2026-11-28",
    "terms": ["..."],
    "notes": "..."
  }
  ```
- **Validation, Conflict & Tax Resolution Rules:**
  1. Lock `Opportunity` (`FOR UPDATE`), then `OpportunityQuotation` (`FOR UPDATE`).
  2. **Idempotency Replay:** If `quotation.status == 'Activated'` and `idempotencyKey` matches `quotation.activation_idempotency_key` -> return `200 OK` (`idempotentReplay: true`) with existing Quotation + PI.
  3. **Idempotency Conflict:** If `quotation.status == 'Activated'` with different/missing key -> `409 QUOTATION_ALREADY_ACTIVATED`; if `idempotencyKey` belongs to another quotation -> `409 IDEMPOTENCY_KEY_REUSED`.
  4. **State Guard:** If `quotation.status != 'Draft'` -> `409 INVALID_QUOTATION_STATE`.
  5. **Prior Activation-PI Guard:** If any `ProformaInvoice` already exists with `quotation_id == quotation.id AND lifecycle_origin == 'ACTIVATION'` -> `409 PI_ALREADY_EXISTS_FOR_VERSION`.
  6. **Explicit Active Conflict Guard (`DEC-06`):** Never auto-deactivate an existing active quotation or active PI inside `/activate`. If another quotation on the Opportunity has `is_active == true` **or** an active PI (`is_active == true`) exists on the Opportunity -> rollback any writes, log `CRM_QUOTATION_ACTIVATION_CONFLICT`, and return **`409 Conflict` (`error_code = "ACTIVE_QUOTATION_EXISTS"`)** conforming to `ActiveQuotationConflictResponse`:
     - **Response Schema (`ActiveQuotationConflictResponse`):**
       - `error_code`: `string` (`"ACTIVE_QUOTATION_EXISTS"`)
       - `activeQuotationId`: `string | null`
       - `activeQuotationNumber`: `string | null`
       - `activeVersion`: `string | null`
       - `activePiId`: `string | null`
       - `activePiNumber`: `string | null`
       - `activePiStatus`: `"Issued" | string | null`
       - `activePiLifecycleOrigin`: `"ACTIVATION" | "LEGACY" | null`
       - `resolutionMode`: `"DEACTIVATE_QUOTATION" | "ADMIN_RECONCILE_ORPHANED_PI"`
     - **Example Payload (Paired Active Quotation + Active PI):**
       ```json
       {
         "error_code": "ACTIVE_QUOTATION_EXISTS",
         "activeQuotationId": "uuid-or-null",
         "activeQuotationNumber": "QT-00025-or-null",
         "activeVersion": "V3-or-null",
         "activePiId": "pi-uuid-or-null",
         "activePiNumber": "REVY/PI/2026-27/0001-or-null",
         "activePiStatus": "Issued-or-null",
         "activePiLifecycleOrigin": "ACTIVATION-or-LEGACY-or-null",
         "resolutionMode": "DEACTIVATE_QUOTATION | ADMIN_RECONCILE_ORPHANED_PI"
       }
       ```
     - **Three Canonical Conflict Scenarios:**
       1. **Active Quotation + Active PI (`activeQuotationId != null`, `activePiId != null`, `resolutionMode = "DEACTIVATE_QUOTATION"`):** Both quotation and PI metadata fields are populated. Client obtains explicit user confirmation, calls `POST /crm/quotations/{activeQuotationId}/deactivate` (Transaction 1), and then retries `/activate` (Transaction 2).
       2. **Active Quotation WITHOUT Active PI (`activeQuotationId != null`, `activePiId == null`, `resolutionMode = "DEACTIVATE_QUOTATION"`):** `activeQuotationId`, `activeQuotationNumber`, and `activeVersion` are populated; **`activePiId`, `activePiNumber`, `activePiStatus`, and `activePiLifecycleOrigin` MUST all be `null`**. Client obtains explicit user confirmation, calls `POST /crm/quotations/{activeQuotationId}/deactivate` (Transaction 1 — deactivating the quotation without touching any PI), and retries `/activate` (Transaction 2).
       3. **Orphaned Active PI WITHOUT Active Quotation (`activeQuotationId == null`, `activePiId != null`, `resolutionMode = "ADMIN_RECONCILE_ORPHANED_PI"`):** **`activeQuotationId`, `activeQuotationNumber`, and `activeVersion` MUST all be `null`**, while `activePiId`, `activePiNumber`, `activePiStatus`, and `activePiLifecycleOrigin` are populated. The client **MUST NEVER call** `POST /crm/quotations/{id}/deactivate` with a missing/`null` quotation ID; instead, a `CRM_ADMIN` reconciles the orphaned active PI via `POST /crm/proforma-invoices/{activePiId}/reconcile-deactivate` before retrying `/activate`.
  7. **Snapshot & Item Validation:** At least 1 active service item (`quantity > 0`, `unitPrice >= 0`); optional line `discountAmount` (`0 <= discountAmount <= grossLineTotal`); `addressSnapshot` must contain `companyName`, `city`, `state`, `country` (`422 MISSING_ADDRESS_SNAPSHOT` if incomplete).
  8. **Tax Configuration & GSTIN/State Resolution (`DEC-03`, `UQ-02` — Correction 6):**
     - `taxType` ∈ `{INTRA_STATE, INTER_STATE, EXEMPT}`. **Never automatically treat foreign currency (`currency != 'INR'`) as `EXEMPT`** — foreign currency follows requested `taxType` and inherits `quotation.currency` + `crm_currencies.symbol`.
     - If `taxConfigurationId` is provided: load matching row and require `is_active == true` AND `taxConfiguration.tax_type == taxType` (`422 INVALID_TAX_CONFIGURATION` otherwise).
     - If `taxConfigurationId` is **omitted**: query active `TaxConfiguration` rows where `is_active == true AND tax_type == taxType`:
       - For `INTRA_STATE` / `INTER_STATE`: if **0 rows** -> `422 TAX_CONFIGURATION_NOT_FOUND`; if **>1 rows** -> `422 AMBIGUOUS_TAX_CONFIGURATION` (returns candidate IDs/names for explicit user selection); if **1 row** -> select it.
       - For `EXEMPT`: if **>1 rows** -> `422 AMBIGUOUS_TAX_CONFIGURATION`; if **1 row** -> verify `CGST=0, SGST=0, IGST=0`; if **0 rows** -> allow explicit `EXEMPT` at `0.00%` (audited in `financial_snapshot`).
     - Validate rate signs: `INTRA_STATE` (`CGST > 0`, `SGST > 0`, `IGST == 0`); `INTER_STATE` (`IGST > 0`, `CGST == 0`, `SGST == 0`); `EXEMPT` (all `0`).
     - **GSTIN vs Address-State Mismatch Check:** Extract state code from `addressSnapshot.gstin[:2]` (when present) and compare against normalized `addressSnapshot.state` AND Company Settings GSTIN (`24` Gujarat) vs requested `taxType`. If `addressSnapshot.gstin` contradicts `addressSnapshot.state`, OR if requested `taxType` contradicts customer GSTIN/state regime (`INTRA_STATE` vs `INTER_STATE`), reject with **`422 GSTIN_STATE_MISMATCH`** unless `confirmStateMismatch == true` is explicitly passed (and audited in `financial_snapshot` + `audit_logs.reason`).
  9. **Atomic Execution:** Run `FinancialCalculator` (`ROUND_HALF_UP`, 2 decimals), update Quotation totals/status (`Activated`, `is_active = true`), allocate `REVY/PI/{FY}/{0001}` (`lifecycle_origin = 'ACTIVATION'`), insert `ProformaInvoice` (`is_active = true`, overriding `DEFAULT false`) + `ProformaInvoiceRevision` (`currency = quotation.currency`, full `financial_snapshot`) + `ProformaInvoiceItem`s, transition Opportunity stage to `PI Issued` (`DEC-07`), emit `CRM_FINANCIAL_CALCULATED`, `CRM_QUOTATION_ACTIVATED`, `CRM_PROFORMA_INVOICE_CREATED`, `CRM_PI_SNAPSHOT_CREATED` in one atomic commit.

---

## 5. Proforma Invoice & CRM Audit Endpoints (Correction 8)

- **`GET /crm/opportunities/{opp_id}/proforma-invoices`** (`crm.pi.view`): Returns all PIs (`ACTIVATION` + `LEGACY`, active + inactive historically `Issued` PIs) with `piNumber`, `quotationId`, `quotationNumber`, `quotationVersion`, `lifecycleOrigin`, `issuedAt`, `piDate`, `status`, `isActive`, `grandTotal`, `currency`.
- **`GET /crm/proforma-invoices/{pi_id}` & `/html`** (`crm.pi.view`): Renders strictly from stored snapshots (`address_snapshot`, `customer_snapshot`, `company_snapshot`, `financial_snapshot`, `terms_snapshot`, `items`) without reading live `Account`, `Service`, or `TaxConfiguration` rows.
- **`PUT / PATCH / DELETE /crm/proforma-invoices/{pi_id}`, `POST .../revisions`, `POST /proforma-invoices`**: Blocked for **ALL** roles -> `403 Forbidden`.
- **`POST /crm/proforma-invoices/{pi_id}/reconcile-deactivate`** (`CRM_ADMIN` only — orphaned/legacy active PI reconciliation):
  - **Preconditions:** PI must have `is_active == true`, and must **either** have `quotation_id IS NULL` **or** reference a quotation whose `status != 'Activated'` / `is_active == false` (if linked to a live `'Activated'` quotation, rejects with **`409 LINKED_QUOTATION_IS_ACTIVE`** so normal `/quotations/{id}/deactivate` is used instead). Requires non-empty `reason` (`422 REASON_REQUIRED`).
  - **Behaviour:** Sets `pi.is_active = false`, `pi.deactivated_at = NOW()`, `pi.deactivated_by_id = actor.id` (preserving `status = 'Issued'` and all master/revision snapshots per `trg_pi_master_immutable`) in its own transaction and emits `CRM_ORPHANED_PI_RECONCILED_DEACTIVATED` (`reason` recorded in `audit_logs`).
- **`GET /crm/audit-logs` & `/export`** (`crm.audit.view` via explicit `require_crm_audit_viewer` — **`CRM_ADMIN` ONLY** per approved decision; `CRM_SALES_MANAGER`, `CRM_SALES_EXECUTIVE`, `CRM_SALES_COORDINATOR`, `CRM_FINANCE_MANAGER`, `BMS_ADMIN`, and Global Admins `IT_ADMIN`/`DIRECTOR` when not holding the `CRM_ADMIN` module role receive **`403 Forbidden`** — never silently broadened via generic wildcard bypass): Paginated, strictly filtered by `AuditLog.application == 'CRM'`.
