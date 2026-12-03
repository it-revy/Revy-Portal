# PHASE 2: SECURITY, RBAC, IMMUTABILITY & AUDIT DESIGN

**Document ID:** `PHASE2_SECURITY_RBAC_DESIGN.md`  
**Phase:** Phase 2 — Technical Architecture & Implementation Design (Design Only)  
**Status:** Final Phase 2 Revision — All RBAC, Conflict, Immutability & Audit Classification Corrections Applied  
**Approved Decisions Incorporated:** `DEC-01`–`DEC-07`, `BR-001`–`BR-005`, `UQ-01`–`UQ-03`

---

## 1. Security Objectives & Threat Model

1. **Standardized CRM RBAC (`init_roles.py`, `init_modules.py`, `crm/permissions.py`):** Full alignment with approved Sales empowerment (`CRM_SALES_MANAGER`, `CRM_SALES_EXECUTIVE`, `CRM_SALES_COORDINATOR` can create/edit Drafts, activate/deactivate quotations, and view/print PIs), read-only `CRM_FINANCE_MANAGER`, strict `CRM_ADMIN`-only CRM audit access, and explicit Global Admin treatment.
2. **Audit Integrity & Strict Historical Entity/Action Matching:** Append-only `audit_logs` at API, ORM, and PostgreSQL trigger layers, plus strict paired `(action, entity_type)` classification against the 75 distinct verified backend CRM `(action, entity_type)` pairs (never classifying by `action` alone).
3. **PI Master, Revision, Item & Quotation Immutability:** PostgreSQL-level trigger protection on `crm_proforma_invoices` master fields (`trg_pi_master_immutable`), revisions, items, and locked quotations, plus strict snapshot-only HTML rendering.
4. **Concurrent Parent Account Cycles:** PostgreSQL advisory lock (`pg_advisory_xact_lock`) + ID-sorted `FOR UPDATE` row locks + `ck_accounts_no_self_parent`.

---

## 2. Standardized Role & Permission Matrix (Approved RBAC Decisions)

Authoritative portal roles from `core/init_roles.py` & `core/init_modules.py`:
- **Global Admins:** `IT_ADMIN`, `DIRECTOR` (migrated legacy `CEO`), carrying system-wide `*` permission in `core/dependencies.py`.
- **CRM Module Roles:** `CRM_ADMIN`, `CRM_SALES_MANAGER`, `CRM_SALES_EXECUTIVE`, `CRM_SALES_COORDINATOR`, `CRM_FINANCE_MANAGER`.

### Explicit Global Admin Treatment (No Silent CRM Audit Broadening)

- For commercial operations (`crm.account.*`, `crm.quotation.view`, `crm.quotation.write`, `crm.quotation.activate`, `crm.pi.view`, `crm.catalogue.manage`), existing FastAPI `require_permission` / `require_any_permission` in `core/dependencies.py:259-302` grants access to Global Admins (`current_user.is_global_admin == True`) alongside users holding explicit CRM module permissions.
- **Exception for CRM Audit Logs (`GET /crm/audit-logs`, `/export`):** Per the approved CRM governance decision restricting CRM audit log viewing strictly to **`CRM_ADMIN` only**, the `/crm/audit-logs` routes **do not** use generic `require_permission("crm.audit.view")` (which silently bypasses checks for `is_global_admin`). Instead, they enforce a dedicated dependency (`require_crm_audit_viewer`) checking explicit `CRM_ADMIN` module-role membership and `crm.audit.view`. Thus `IT_ADMIN` and `DIRECTOR` receive **`403 Forbidden`** on `/crm/audit-logs` unless explicitly assigned the `CRM_ADMIN` role in CRM User Hub — preventing silent privilege broadening while leaving global platform/BMS (`breakfast.audit.view`) controls untouched.

| Capability / Endpoint Group | Permission / Dependency | `CRM_ADMIN` | `CRM_SALES_MANAGER` | `CRM_SALES_EXECUTIVE` | `CRM_SALES_COORDINATOR` | `CRM_FINANCE_MANAGER` (Read-Only) | `IT_ADMIN` / `DIRECTOR` (Global Admin) | `BMS_ADMIN` / Non-CRM |
|---|---|---|---|---|---|---|---|---|
| View Accounts, Opportunities, Quotations | `crm.quotation.view` | Allow | Allow | Allow | Allow | Allow | Allow (`*`) | Deny (`403`) |
| View & Print Proforma Invoices (`/html`, list/detail) | `crm.pi.view` | Allow | Allow | Allow | Allow | Allow | Allow (`*`) | Deny (`403`) |
| Create / Edit Account, Parent Link, `addressSync` | `crm.account.create` / `edit` | Allow | Allow | Allow | Allow | **Deny (`403`)** | Allow (`*`) | Deny (`403`) |
| Create / Edit `Draft` Quotation & Clone Version | `crm.quotation.write` | Allow | **Allow** | **Allow** | **Allow** | **Deny (`403`)** | Allow (`*`) | Deny (`403`) |
| Activate & Deactivate Quotation Versions (Issues PI) | `crm.quotation.activate` | Allow | **Allow** | **Allow** | **Allow** | **Deny (`403`)** | Allow (`*`) | Deny (`403`) |
| Direct PI Create / Edit / Delete / Manual Revision | **Disabled (`403 FORBIDDEN`)** | **Deny (`403`)** | **Deny (`403`)** | **Deny (`403`)** | **Deny (`403`)** | **Deny (`403`)** | **Deny (`403`)** | **Deny (`403`)** |
| Reconcile Orphaned/Legacy Active PI (`POST /proforma-invoices/{pi_id}/reconcile-deactivate`) | Explicit `CRM_ADMIN` check + mandatory `reason` | **Allow** | **Deny (`403`)** | **Deny (`403`)** | **Deny (`403`)** | **Deny (`403`)** | **Deny (`403`)** unless holding `CRM_ADMIN` | **Deny (`403`)** |
| Manage Services, Packages, Tax Configs, Company Settings | `crm.catalogue.manage` | Allow | Deny (`403`) | Deny (`403`) | Deny (`403`) | Deny (`403`) | Allow (`*`) | Deny (`403`) |
| View CRM Audit Logs (`GET /crm/audit-logs`, `/export`) | **`require_crm_audit_viewer` (`CRM_ADMIN`)** | **Allow** | **Deny (`403`)** | **Deny (`403`)** | **Deny (`403`)** | **Deny (`403`)** | **Deny (`403`)** unless holding `CRM_ADMIN` | **Deny (`403`)** |
| View Breakfast Audit Logs (`GET /audit-logs`) | `breakfast.audit.view` | **Deny (`403`)** | **Deny (`403`)** | **Deny (`403`)** | **Deny (`403`)** | **Deny (`403`)** | Allow (`*`) | `BMS_ADMIN` Only |
| Mutate or Delete `audit_logs` | **Non-existent** | Deny (`405`/`42501`) | Deny | Deny | Deny | Deny | Deny | Deny |

---

## 3. Strict Verified CRM Action-to-Entity Mapping & Append-Only Audit

### 3.1 Verification Against Existing Backend Schema (`audit/model.py` & `audit/service.py`)

Verified codebase inspection shows:
1. Pre-Phase 3 `audit_logs` (`backend/app/audit/model.py`) has no `entity_type` column yet; Migration 2 adds `entity_type VARCHAR(60) NULL`.
2. In `AuditService.log()`, only calls passing `recordId` / `target_record_id` populated `target_record_id`; `catalogue_service._audit` (`entity`), `nurturing_service.py` (`leadId`), and some `service.py` / `invoice_service.py` calls left `target_record_id = NULL`.
3. Across `backend/app/crm/` (`service.py`, `catalogue_service.py`, `invoice_service.py`, `nurturing_service.py`), **75 distinct verified historical CRM `(action, entity_type)` pairs** exist in source code (excluding role names and non-audit UI text).

### 3.2 Canonical Verified Action-to-Entity Mapping (No Inference by Action Alone)

Historical classification to `application = 'CRM'` **MUST require BOTH** (a) exact verified `action` AND (b) exact matching canonical `entity_type` from this table:

| Canonical `entity_type` | Exact Verified `action` Strings (from `backend/app/crm/*.py`) | Legacy `target_record_id` Evidence Source (when `entity_type IS NULL`) |
|---|---|---|
| `ACCOUNT` | `CRM_ACCOUNT_CREATED`, `CRM_ACCOUNT_UPDATED` | `accounts.id` (`recordId` verified in `service.py:1107,1278`) |
| `CONTACT` | `CRM_CONTACT_CREATED`, `CRM_CONTACT_UPDATED` | `contacts.id` (`recordId` verified in `service.py:1613,1770`) |
| `LEAD` | `CRM_LEAD_CREATED`, `CRM_LEAD_REASSIGNED`, `CRM_LEAD_STATUS_CHANGED`, `CRM_LEAD_QUALIFIED`, `CRM_LEAD_DISQUALIFIED`, `CRM_CUSTOMER_RESPONSE_RECORDED`, `CRM_NURTURING_ACTIVITY_COMPLETED`, `CRM_NURTURING_ACTIVITY_RESCHEDULED`, `CRM_NURTURING_ACTIVITY_SKIPPED`, `CRM_NURTURING_PAUSED`, `CRM_NURTURING_RESUMED`, `CRM_NURTURING_CANCELLED` | `leads.id` (`recordId` verified in `service.py:2061,2296,2313,2387,3700,3811`) |
| `COMMUNICATION` | `CRM_COMMUNICATION_LOGGED` | `lead_communications.id` (`recordId` verified in `service.py:5982,6094`) |
| `OPPORTUNITY` | `CRM_OPPORTUNITY_CREATED`, `CRM_OPPORTUNITY_STAGE_CHANGED`, `CRM_OPPORTUNITY_UPDATED`, `CRM_OPPORTUNITY_ORDER_CONFIRMED`, `CRM_OPPORTUNITY_PAYMENT_TRACKING_STARTED`, `CRM_OPPORTUNITY_MARKED_DORMANT`, `CRM_OPPORTUNITY_REACTIVATED`, `CRM_OPPORTUNITY_REQUIREMENTS_ROUTED`, `CRM_OPPORTUNITY_REOPENED` | `crm_opportunities.id` (`recordId` verified in `service.py:4024`) |
| `MILESTONE` | `CRM_MILESTONE_CREATED`, `CRM_MILESTONE_STATUS_CHANGED`, `CRM_MILESTONE_DELETED` | Legacy `target_record_id` not set; matches when `entity_type = 'MILESTONE'` |
| `QUOTATION` | `CRM_QUOTATION_CREATED`, `CRM_QUOTATION_UPDATED`, `CRM_QUOTATION_SUBMITTED`, `CRM_QUOTATION_APPROVED`, `CRM_QUOTATION_REJECTED`, `CRM_QUOTATION_SHARED`, `CRM_QUOTATION_REVISED`, `CRM_QUOTATION_SAVED` | Legacy `target_record_id` not set; matches when `entity_type = 'QUOTATION'` |
| `QUOTATION_ITEM` | `CRM_QUOTATION_ITEM_ADDED`, `CRM_QUOTATION_PACKAGE_ADDED`, `CRM_QUOTATION_ADDON_ADDED`, `CRM_QUOTATION_CUSTOM_ITEM_ADDED`, `CRM_QUOTATION_ITEM_REMOVED` | Legacy `target_record_id` not set; matches when `entity_type = 'QUOTATION_ITEM'` |
| `PROFORMA_INVOICE` | `CRM_PROFORMA_INVOICE_CREATED`, `CRM_PROFORMA_INVOICE_EDITED`, `CRM_PROFORMA_INVOICE_REVISED` | `crm_proforma_invoices.id` (`recordId` verified in `invoice_service.py:1008`) |
| `COMPANY_SETTINGS` | `CRM_COMPANY_SETTINGS_UPDATED`, `CRM_COMPANY_SIGNATURE_UPLOADED`, `CRM_COMPANY_SIGNATURE_REMOVED` | Legacy `target_record_id` not set; matches when `entity_type = 'COMPANY_SETTINGS'` |
| `CRM_USER` | `CRM_USER_ASSIGNED_TO_MODULE`, `CRM_USER_MEMBERSHIP_REMOVED`, `CRM_USER_ACCESS_GRANTED`, `CRM_USER_ACCESS_REVOKED`, `CRM_USER_ROLE_CHANGED` | `users.id` (`recordId` verified in `service.py:599,687`) |
| `SERVICE_CATEGORY` | `CRM_CATALOGUE_CATEGORY_CREATED`, `CRM_CATALOGUE_CATEGORY_UPDATED`, `CRM_CATALOGUE_CATEGORY_DELETED`, `CRM_CATALOGUE_CATEGORY_RESTORED` | Legacy `target_record_id` not set; matches when `entity_type = 'SERVICE_CATEGORY'` |
| `BILLING_UNIT` | `CRM_CATALOGUE_BILLING_UNIT_CREATED`, `CRM_CATALOGUE_BILLING_UNIT_UPDATED` | Matches when `entity_type = 'BILLING_UNIT'` |
| `REPORTING_UNIT` | `CRM_CATALOGUE_REPORTING_UNIT_CREATED`, `CRM_CATALOGUE_REPORTING_UNIT_UPDATED` | Matches when `entity_type = 'REPORTING_UNIT'` |
| `SAMPLE_TYPE` | `CRM_CATALOGUE_SAMPLE_TYPE_CREATED`, `CRM_CATALOGUE_SAMPLE_TYPE_UPDATED` | Matches when `entity_type = 'SAMPLE_TYPE'` |
| `TESTING_METHOD` | `CRM_CATALOGUE_TESTING_METHOD_CREATED`, `CRM_CATALOGUE_TESTING_METHOD_UPDATED` | Matches when `entity_type = 'TESTING_METHOD'` |
| `CURRENCY` | `CRM_CATALOGUE_CURRENCY_CREATED`, `CRM_CATALOGUE_CURRENCY_UPDATED` | Matches when `entity_type = 'CURRENCY'` |
| `TAX_CONFIGURATION` | `CRM_CATALOGUE_TAX_CONFIG_CREATED`, `CRM_CATALOGUE_TAX_CONFIG_UPDATED` | Matches when `entity_type = 'TAX_CONFIGURATION'` |
| `SERVICE` | `CRM_CATALOGUE_SERVICE_CREATED`, `CRM_CATALOGUE_SERVICE_UPDATED`, `CRM_CATALOGUE_SERVICE_DELETED` | Matches when `entity_type = 'SERVICE'` |
| `PACKAGE` | `CRM_CATALOGUE_PACKAGE_CREATED`, `CRM_CATALOGUE_PACKAGE_UPDATED` | Matches when `entity_type = 'PACKAGE'` |
| `PACKAGE_VERSION` | `CRM_CATALOGUE_PACKAGE_VERSION_CREATED` | Matches when `entity_type = 'PACKAGE_VERSION'` |

- **Strict Rule & Application Preservation:**
  - Eligible legacy `application` values for CRM reclassification are **strictly limited** to `NULL`, empty string `''`, or the legacy un-scoped default `'BREAKFAST'` (`audit/model.py:14`, `audit/repository.py:15`).
  - Existing classifications belonging to any other application (such as `'PLATFORM'`, `'AUTH'`, `'LMS'`, `'IMS'`, `'FINANCE'`, `'HR'`, `'OTHER_APP'`) **MUST always be preserved untouched**, even if `(action, entity_type)` matches the table above.
  - A record with a valid CRM `action` and an unrelated `entity_type` (e.g., `'BREAKFAST_ORDER'`), or `entity_type IS NULL` with no verified DB target proof, or an unlisted `CRM_*` action with a CRM `entity_type`, or a non-CRM action (`USER_LOGIN`, `BREAKFAST_ORDER_CREATED`) with a CRM `entity_type` MUST **NEVER** be classified as `application = 'CRM'`.
- All **post-Phase 3** CRM audit writes pass explicit `application="CRM"` and canonical `entity_type` atomically inside `AuditService`.

### 3.3 Multi-Layer Append-Only Protection on `audit_logs`
1. **API (`GET`-only):** `/crm/audit-logs` & `/export` restricted to `CRM_ADMIN` only via `require_crm_audit_viewer`, filtered `application = 'CRM'`.
2. **ORM (`before_flush`):** Blocks any dirty/deleted `AuditLog` instance (`PermissionDeniedError`).
3. **PostgreSQL Trigger (`trg_audit_logs_append_only`):** `BEFORE UPDATE OR DELETE ON audit_logs FOR EACH ROW EXECUTE FUNCTION prevent_audit_log_mutation();` (`SQLSTATE 42501`), installed strictly **after** Migration 2 historical classification completes.

---

## 4. PI Master, Revision, Item & Quotation Immutability

| Protected Table | Trigger Name | Permitted Operations | Blocked Operations (`SQLSTATE 42501`) |
|---|---|---|---|
| `crm_proforma_invoices` (Master) | `trg_pi_master_immutable` | `INSERT`; `UPDATE` **strictly** when `OLD.is_active = true AND NEW.is_active = false` changing only `(is_active, deactivated_at, deactivated_by_id, updated_at)` | Any `DELETE`; any `UPDATE` modifying `id`, `pi_number`, `opportunity_id`, `quotation_id`, `account_id`, `current_revision_number`, `financial_year`, `status`, `lifecycle_origin`, `issued_at`, `created_by_id`, `created_at` |
| `crm_proforma_invoice_revisions` | `trg_pi_revision_immutable` | `INSERT` only | All `UPDATE` and `DELETE` |
| `crm_proforma_invoice_items` | `trg_pi_item_immutable` | `INSERT` only | All `UPDATE` and `DELETE` |
| `crm_opportunity_quotations` | `trg_quotation_immutable` | `INSERT`; `UPDATE`/`DELETE` on `'Draft'`; `UPDATE` `Activated → Deactivated` modifying only `(status, is_active, deactivated_at, deactivated_by_id, deactivation_reason, updated_at, updated_by_id)` | `DELETE` on non-`Draft`; any commercial/snapshot/key/lineage edit once `Activated` or `Deactivated` |
| `crm_opportunity_quotation_items` | `trg_quotation_item_immutable` | `INSERT`/`UPDATE`/`DELETE` while parent quotation `status = 'Draft'` | Any `INSERT`/`UPDATE`/`DELETE` when parent `status IN ('Activated', 'Deactivated')` |

All triggers are paired with SQLAlchemy `before_flush` listeners so both PostgreSQL production and SQLite unit tests enforce identical invariants.

---

## 5. Concurrent Parent Account Cycle Protection

1. `CONSTRAINT ck_accounts_no_self_parent CHECK (parent_account_id IS NULL OR parent_account_id <> id)`.
2. Before updating `parent_account_id`: acquire `SELECT pg_advisory_xact_lock(hashtext('crm_account_hierarchy'));`, lock `{account.id, new_parent_id}` via `FOR UPDATE` in sorted ID order, and walk the ancestor chain (`FOR UPDATE`, `max_depth = 20`, visited set), rejecting cycles with `422 ACCOUNT_HIERARCHY_CYCLE`.
