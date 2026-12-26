# REVY Portal — Phase 4 API, RBAC Matrix & Audit Event Register

**Document ID:** `PHASE4_API_RBAC_AUDIT_REGISTER`  
**Date:** 2026-12-05  
**Scope Rule:** Cleanly separates **Verified Current Implementation (`f5a6b7c8d9e0`)** from **Planned Phase 4 Additions (`Pending Business Approval` — Not Implemented)**.

---

## 1. Verified Current RBAC Matrix (`init_roles.py` & `init_modules.py`)

### 1.1 Global System Roles ([init_roles.py](file:///c:/Users/kavav/OneDrive/Desktop/REVY/Revy_Portal/backend/app/core/init_roles.py))
| Role Code | Scope | Permission Assignment | Special Segregation Rules |
|---|---|---|---|
| `IT_ADMIN` | Global (`*`) | All `63` seeded permissions | **Excluded** from explicit `CRM_ADMIN`-only gates (`require_crm_audit_viewer`, `require_crm_admin_only`) unless user also holds `CRM_ADMIN` module role. |
| `DIRECTOR` | Global (`*`) | All `63` seeded permissions | Migrated from retired `CEO`. |

### 1.2 Current Module & Role Status ([init_modules.py](file:///c:/Users/kavav/OneDrive/Desktop/REVY/Revy_Portal/backend/app/core/init_modules.py))
- **`CRM` (`is_active=True`):** `CRM_ADMIN` (full CRM module permissions including `crm.user.manage`, `crm.catalogue.manage`, `crm.audit.view`), `CRM_SALES_MANAGER` (excludes user/catalogue manage & CRM audit), `CRM_SALES_EXECUTIVE` & `CRM_SALES_COORDINATOR` (lead/opp/quote draft+activate/PI view), `CRM_FINANCE_MANAGER` (read-only view on leads/accounts/contacts/opps/quotes/PIs).
- **`BMS` (`is_active=True`), `USERS` (`is_active=True`):** Active breakfast & user administration roles.
- **`LMS` (`is_active=False` — Dormant):** Seeded role shells `LMS_ADMIN`, `LMS_RD_HEAD`, `LMS_SUPERVISOR`, `LMS_TEAM` *(no permissions assigned yet — gated on `WP-4.1`, `D-03`, `D-06`)*.
- **`IMS` (`is_active=False` — Dormant):** Seeded role shells `IMS_ADMIN`, `IMS_INVENTORY_MANAGER`, `IMS_STORE_EXECUTIVE` *(no permissions assigned yet — gated on `WP-4.2`, `D-07`)*.
- **`MIS`, `LEAVE`, `DWR`, `REPORTS` (`is_active=False`):** Dormant stub modules.

### 1.3 Planned Phase 4 RBAC Additions *(Pending Written Business Approval)*
| Work Package | Proposed Roles / Permissions | Status |
|---|---|---|
| **`WP-4.3`** (`D-01`, `D-02`) | `OPERATIONS_HEAD` (parameterized vs `DIRECTOR` per `D-02.a`), `crm.opportunity.po_verify`, `crm.consulting.view`, `crm.consulting.draft`, `crm.consulting.assign`, `crm.consulting.activate`, `crm.milestone.approve` | **Pending Approval (`D-01`, `D-02`)** |
| **`WP-4.1`** (`D-03`, `D-06`) | Activate `LMS` module + map `LMS_TEAM` / `LMS_SUPERVISOR` / `LMS_RD_HEAD` / `LMS_ADMIN` 3-tier permissions | **Pending Approval (`D-03`, `D-06`)** |
| **`WP-4.2`** (`D-07`) | Activate `IMS` module + map `IMS_*` SKU/PO/stock permissions | **Pending Approval (`D-07`)** |
| **`WP-4.4`** (`D-09`, `D-10`) | Statutory `BILLING` module/roles & Finance invoice/UTR permissions | **Blocked (`D-09`, `D-10`)** |

---

## 2. Verified Baseline Audit Event Register ([audit/service.py](file:///c:/Users/kavav/OneDrive/Desktop/REVY/Revy_Portal/backend/app/audit/service.py))

- **Immutability Controls:** PostgreSQL `trg_audit_logs_append_only` & `trg_audit_logs_provenance` (`'O'`) + `orm_guards.py` block `UPDATE`/`DELETE` on `audit_logs`.
- **Segregation:** `/api/v1/audit-logs` enforces `exclude_application="CRM"`; `/api/v1/crm/audit-logs` & `/export` enforce `application="CRM"` and `require_crm_audit_viewer` (`CRM_ADMIN`-only).
- **Verified Entity Hints Currently Active (`_ACTION_ENTITY_HINTS`):**
  - `CRM_ACCOUNT_*` (`ACCOUNT`), `CRM_CONTACT_*` (`CONTACT`), `CRM_LEAD_*` / `CRM_CUSTOMER_RESPONSE_*` / `CRM_NURTURING_*` (`LEAD`), `CRM_COMMUNICATION_*` (`COMMUNICATION`), `CRM_OPPORTUNITY_*` (`OPPORTUNITY`), `CRM_MILESTONE_*` (`MILESTONE`), `CRM_QUOTATION_*` (`QUOTATION`/`QUOTATION_ITEM`), `CRM_PROFORMA_INVOICE_*` / `CRM_PI_*` / `CRM_ORPHANED_PI_*` (`PROFORMA_INVOICE`), `CRM_COMPANY_*` (`COMPANY_SETTINGS`), `CRM_USER_*` (`CRM_USER`), `CRM_CATALOGUE_*`.
- **Planned Phase 4 Audit Events *(Pending Approval — Not Implemented)*:**
  - `WP-4.3`: `CRM_OPPORTUNITY_PO_VERIFIED`, `CRM_CONSULTING_DRAFT_CREATED`, `CRM_CONSULTING_DRAFT_UPDATED`, `CRM_CONSULTING_CONSULTANT_ASSIGNED`, `CRM_CONSULTING_ACTIVATED`, `CRM_CONSULTING_COMPLETED`, `CRM_CONSULTING_TERMINATED`, `CRM_CONSULTING_RENEWED`, `CRM_MILESTONE_SIGNED_OFF`.
  - `WP-4.1` (`application="LMS"`), `WP-4.2` (`application="IMS"`), `WP-4.4` (`application="BILLING"`), `WP-4.5` (`CRM_REVENUE_SNAPSHOT_*`).

---

## 3. Baseline API Mount Summary ([main.py#L151-L174](file:///c:/Users/kavav/OneDrive/Desktop/REVY/Revy_Portal/backend/app/main.py#L151-L174))

- Active API routers mounted under both `/api/v1` and `/api`: `auth`, `employees`, `breakfast*`, `reports`, `audit`, `settings`, `holiday`, `order`, `notifications`, `finance`, `users`, `modules`, `bms_memberships`, `beverage`, `crm`, `catalogue`, `invoice`, plus stub `/status` routers for `lms`, `ims`, `leave`, `mis`, `dwr`.
- Legacy Phase 5A quotation routes `/submit`, `/approve`, `/share`, `/revise`, `/save-current` return `403 ROUTE_RETIRED` ([crm/router.py#L1238-L1254](file:///c:/Users/kavav/OneDrive/Desktop/REVY/Revy_Portal/backend/app/crm/router.py#L1238-L1254)).
- Direct PI mutation routes return `403 DIRECT_PI_MUTATION_DISABLED` ([invoice_router.py](file:///c:/Users/kavav/OneDrive/Desktop/REVY/Revy_Portal/backend/app/crm/invoice_router.py)).
