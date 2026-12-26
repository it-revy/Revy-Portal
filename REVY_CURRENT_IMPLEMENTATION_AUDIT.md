# REVY Portal – Current Implementation & Change Audit

**Audit Date:** 2026-12-12  
**Audit Mode:** Read-Only Source, Git, Schema, Test & Build Inspection  
**Base Commit:** `ad13cfb` (`docs(crm): finalize Phase 5 staging handover documentation`)  

---

## 1. Executive Summary

Since the last committed baseline (`ad13cfb`), the REVY Portal codebase has undergone major uncommitted architectural refactoring inside the **CRM** module across four consecutive workstreams:

1. **Retirement of Combined Commercial Workspace & Proforma Invoice UI:** Removed active frontend routes and components for `CommercialWorkspacePage`, `QuotationFormPage`, `CollateralPage`, `InvoiceDetailPage`, `QuotationManagerModal`, and `InvoicePreparationModal`, archiving 5 of them into `frontend/src/legacy/crm_commercial_reference/`.
2. **New Dedicated Quotation Management & Price List Master:** Added `crm_price_lists`, `crm_price_list_items`, `crm_quotations` (`QT-0001`), and `crm_quotation_items` with dedicated backend routers (`/api/v1/crm/quotation-management/*`) and frontend pages (`QuotationsListPage.jsx`, `QuotationDetailPage.jsx`, `PriceListsPage.jsx`).
3. **Independent Opportunity Items:** Added `crm_opportunity_items` (`OpportunityItem`), backend endpoints (`/api/v1/crm/opportunities/{opportunity_id}/items`), strict whole-number quantity validation (`Integer >= 1`), and an independent **Items** tab in `CrmOpportunityDetailPage.jsx` backed by the existing Service Master (`crm_services`) with zero coupling to Quotation Items.
4. **Opportunity Details, Contacts, Business Area & Currency Master Enhancements:** Restricted Opportunity `businessArea` to `Biogas` and `WWT`, added `exchange_rate` to `crm_currencies`, added `currency_id` FK and `crm_opportunity_additional_contacts` M2M table to `crm_opportunities`, exposed `actualCloseDate` and editable Primary/Additional Contacts in `CrmOpportunityDetailPage.jsx`, and removed the Account Details and Originating Lead Context cards from that page.

**Overall Health & Verification:**
- **Frontend Tests:** 59 / 59 passed (`node --test`).
- **Frontend Production Build:** Passed (`vite build`, 2,035 modules in 938ms).
- **Backend Tests:** 355 passed, **2 failed**, 15 skipped (PostgreSQL-only tests skipped in SQLite mode).
- **Critical Blockers Found:**
  1. **Two Alembic Heads (`d5e6f7a8b9c0` and `f5a6b7c8d9e0`):** `alembic upgrade head` fails with `Multiple head revisions are present`, breaking `backend/migrate.sh` and `test_sqlite_phase3_migrations_upgrade_and_downgrade_parity`.
  2. **Legacy Phase 4 Test Failure:** `test_crm_phase4_pipeline.py::test_opportunity_update_fields` fails (`400`) because it sends `"businessArea": "Wastewater Treatment (WWT)"`, now rejected by strict `{"Biogas", "WWT"}` validation.
  3. **Dangling Frontend Links in `CrmOpportunityEditPage.jsx` & `PackagesPage.jsx`:** Links to retired `/crm/opportunities/:id/quotations`, `/crm/proforma-invoices/:id`, and unregistered `/crm/catalogue/packages/:id/edit` fall through to `/portal`.
  4. **Coexisting Dual Quotation Engines:** Legacy Phase 3 `OpportunityQuotation` (`crm_opportunity_quotations`) and `ProformaInvoice` (`crm_proforma_invoices`) backend APIs/tables remain active alongside the new `crm_quotations` engine.

---

## 2. Git Change Summary

Working tree relative to `HEAD` (`ad13cfb`):
- **Modified (`M`):** 23 files (11 backend, 12 frontend)
- **Deleted (`D`):** 6 files (all frontend; 5 archived in `frontend/src/legacy/crm_commercial_reference/`)
- **Untracked (`??`):** 24 files (7 backend CRM modules, 4 Alembic migrations, 3 backend test files, 6 frontend legacy archive files, 4 frontend active files)
- **Staged:** 0 files (`git diff --cached --stat` is empty)

### Recent Commit Context
| Commit | Summary |
|---|---|
| `ad13cfb` | `docs(crm): finalize Phase 5 staging handover documentation` |
| `61739dc` | `Quatation and Invoive - Phase 3 Implemented` |
| `1977121` | `Bevarages Migration Error Solved` |
| `5eec0a9` | `Beverage module changes` |
| `32e2d4f` | `Sales Funnel Automactic Stage changes when specific process cmompleted` |
| `536f17f` | `Implementation of invoice and queatation` |
| `7132ccc` | `Service Cataloge update and Complete` |
| `f502010` | `Service and Product Implementaion` |

---

## 3. Module-by-Module Implementation Status

### 3.1 CRM Sub-Modules

| Sub-Module | Backend Files | Frontend Files | Status | Notes / Known Gaps |
|---|---|---|---|---|
| **CRM Dashboard** | `crm/router.py`, `crm/service.py` (`/dashboard/metrics`, `/analytics/revenue-metrics`) | `CrmDashboardPage.jsx` | **Complete** | Currency-grouped revenue metrics supported. |
| **Leads & Nurturing** | `crm/model.py`, `crm/nurturing_service.py`, `crm/router.py`, `crm/service.py` | `CrmLeadsPage.jsx`, `CrmLeadDetailPage.jsx`, `CrmLeadEditPage.jsx`, `modules/crm/components/*` | **Complete** | Includes nurturing sequences, timeline, qualification matching, and unqualification. |
| **Sales Funnel / Opportunities** | `crm/model.py`, `crm/schema.py`, `crm/service.py`, `crm/router.py` | `CrmOpportunitiesPage.jsx`, `CrmOpportunityDetailPage.jsx`, `CrmOpportunityEditPage.jsx` | **Complete** (with legacy UI debt) | 6+1 stages (`Enquiry`..`Payment`, `Dormant`). `CrmOpportunityEditPage.jsx` still contains broken links to retired `/quotations` and `/proforma-invoices` routes. |
| **Opportunity Items** | `crm/opportunity_item_model.py`, `crm/opportunity_item_schema.py`, `crm/opportunity_item_service.py`, `crm/router.py` | `CrmOpportunityDetailPage.jsx` (Items tab) | **Complete** | Strictly independent from Quotation Items; integer `quantity >= 1`. |
| **Accounts** | `crm/model.py`, `crm/router.py`, `crm/service.py` | `CrmAccountsPage.jsx`, `CrmAccountDetailPage.jsx` | **Complete** | Structured billing/shipping addresses, hierarchy, reconciliation queue. |
| **Contacts** | `crm/model.py`, `crm/router.py`, `crm/service.py` | `CrmContactsPage.jsx`, `CrmOpportunityDetailPage.jsx` | **Complete** | Supports editable Primary Contact + M2M `crm_opportunity_additional_contacts` on Opportunities. |
| **Quotations (New)** | `crm/quotation_model.py`, `crm/quotation_schema.py`, `crm/quotation_service.py`, `crm/quotation_router.py` | `QuotationsListPage.jsx`, `QuotationDetailPage.jsx`, `quotationService.js` | **Partial** | CRUD + Price List line-item pricing (`QT-0001`) implemented; no status workflow, approvals, revisions, PDF export, or immutability guards yet. |
| **Quotations (Phase 3 Legacy)** | `crm/catalogue_model.py` (`OpportunityQuotation`), `crm/commercial_service.py`, `crm/router.py` | Archived in `legacy/crm_commercial_reference/`; `CrmOpportunityEditPage.jsx` still calls `invoiceService` | **Partial / Superseded** | Backend endpoints still active; frontend workspace retired. |
| **Proforma Invoices** | `crm/invoice_model.py`, `crm/invoice_schema.py`, `crm/invoice_service.py`, `crm/invoice_router.py` | Archived (`CollateralPage.jsx`, `InvoiceDetailPage.jsx`, `InvoicePreparationModal.jsx`) | **Removed (UI) / Active (Backend)** | Active UI routes and sidebar links removed; backend `/proforma-invoices/*` & `/collateral` remain mounted. |
| **Price Lists** | `crm/quotation_model.py` (`PriceList`, `PriceListItem`), `crm/quotation_router.py` | `PriceListsPage.jsx`, `quotationService.js` | **Complete** | Route `/crm/catalogue/price-lists` in `App.jsx` lacks `requiredPermission`/`requiredRole` guard (backend enforces `crm.catalogue.manage` on writes). |
| **Services** | `crm/catalogue_model.py` (`Service`), `crm/catalogue_router.py`, `crm/catalogue_service.py`, `crm/catalogue_seed.py` | `ServicesPage.jsx`, `ServiceDetailPage.jsx`, `ServiceFormPage.jsx` | **Complete** | 61 seeded services across 4 categories; reused by Opportunity Items and Price Lists. |
| **Packages** | `crm/catalogue_model.py` (`Package`, `PackageVersion`), `crm/catalogue_router.py` | `PackagesPage.jsx`, `PackageDetailPage.jsx`, `PackageFormPage.jsx` | **Partial** | `PackagesPage.jsx` line 225 links to `/crm/catalogue/packages/${rowId}/edit`, which is not registered in `App.jsx`. |
| **Categories & Master Data** | `crm/catalogue_model.py`, `crm/catalogue_router.py`, `crm/catalogue_service.py` | `CategoriesPage.jsx`, `MastersPage.jsx` | **Complete** | `MastersPage.jsx` Currencies tab now manages `exchangeRate`. |
| **CRM User Hub & Audit** | `crm/router.py` (`/users/*`, `/audit-logs`), `crm/permissions.py` | `CrmUserHubPage.jsx`, `CrmAuditLogsPage.jsx`, `CrmCompanySettingsPage.jsx` | **Complete** | `CrmAuditLogsPage` restricted to `CRM_ADMIN`. |

### 3.2 Non-CRM Modules

| Module | Backend (`backend/app/`) | Frontend (`frontend/src/`) | Status | Notes / Known Gaps |
|---|---|---|---|---|
| **Auth & Security** | `auth/*`, `core/security.py`, `core/dependencies.py` | `AuthContext.jsx`, `LoginPage.jsx`, `ChangePasswordPage.jsx`, `ForcePasswordChangeModal.jsx` | **Complete** | `EntraIDAuthAdapter.validate_entra_token()` is a placeholder returning `None`. No `/auth/logout` endpoint (stateless JWT). |
| **Users & Roles** | `users/*`, `roles/*` | `UserManagementPage.jsx`, `UserManagementLayout.jsx`, `UserManagementSidebar.jsx` | **Complete** | Authority matrix prevents self-escalation and retired role assignment. |
| **Modules & Portal** | `modules/*`, `core/init_modules.py`, `core/init_roles.py` | `CentralPortalPage.jsx`, `App.jsx` | **Complete** | Active modules: `BMS`, `CRM`, `USERS`. Inactive stubs (`is_active=False`): `MIS`, `LMS`, `IMS`, `LEAVE`, `DWR`, `REPORTS`. |
| **BMS (Breakfast & Beverage)** | `breakfast/*`, `employees/*` | `modules/bms/*`, 15 routed pages + `EmployeeManagementPage.jsx` | **Complete** | `TodayBreakfastListPage.jsx` is orphaned (unrouted). `BMS_BF_MANAGER` sees Audit Trail link (`breakfast.view`) but hits `403` on backend (`breakfast.audit.view`). |
| **Reports** | `reports/*` (`/years`, `/monthly`, `/export-excel`, `/ceo`) | `ReportsPage.jsx`, `CEOViewPage.jsx` | **Complete (BMS) / Pending (Portal)** | BMS financial/attendance & CEO beverage analytics complete; standalone `REPORTS` portal module inactive. |
| **Audit Logs (Core)** | `audit/*` (`/audit-logs`) | `AuditLogsPage.jsx` | **Complete** | Append-only DB triggers on PG + ORM `before_flush` guard. Excludes CRM logs (served separately). |
| **Notifications** | `notifications/*` (`/notifications`) | `Header.jsx` (`<Bell />` button) | **Partial / Unwired** | Backend table/router exist, but `NotificationService` is never called and `Header.jsx` bell button has no `onClick` handler. |
| **Files & Storage** | `files/model.py`, `files/storage.py` | Used indirectly via CRM signature/attachments | **Partial** | `LocalStorageProvider` active; `AzureBlobStorageProvider` raises `NotImplementedError`; no standalone files router. |

---

## 4. CRM Workflow Changes

1. **Sidebar & Navigation (`CrmSidebar.jsx`, `Breadcrumb.jsx`):**
   - Removed `Commercial Workspace` and `Proforma Invoices` links.
   - Added `Quotations` (`/crm/quotations`) and `Price Lists` (`/crm/catalogue/price-lists`).
   - Kept `Company & Invoice Configuration` (`/crm/settings/company-invoice`) under CRM Administration.
   - Leftover code in `CrmSidebar.jsx` line 57 still checks `!location.pathname.endsWith('/quotations')` for Sales Funnel active state.
2. **Opportunity Detail Page (`CrmOpportunityDetailPage.jsx`):**
   - Converted to a clean 2-tab workflow (**Opportunity Details** and **Items**).
   - Removed **Account Details** and **Originating Lead Context** cards from the UI (Account and Lead records/modules remain intact).
   - Made Opportunity Details & Scope editable (`name`, `businessArea`, `expectedCloseDate`, `actualCloseDate`, searchable `currencyId` lookup, `estimatedValue`, `description`, `subStatus`) with Save/Cancel persistence.
   - Replaced read-only Primary Contact display with an editable **Contacts** card supporting Primary Contact selection and optional Additional Contacts.
3. **Business Area Standardization:**
   - `ALLOWED_OPPORTUNITY_BUSINESS_AREAS = {"Biogas", "WWT"}` enforced in `backend/app/crm/schema.py` (`OpportunityCreate`, `OpportunityUpdateRequest`) and frontend dropdowns (`CrmOpportunityDetailPage.jsx`, `CrmOpportunitiesPage.jsx`, `CrmOpportunityEditPage.jsx`, `OpportunityDetailModal.jsx`).
   - Legacy `"Wastewater Treatment (WWT)"`, `"Waste Water"`, and `"Wastewater"` values normalized to `"WWT"` in migration `d5e6f7a8b9c0` and `service.py` formatting.

---

## 5. Opportunity and Quotation Architecture

### 5.1 Opportunities & Opportunity Items (Strictly Independent)
- **Opportunity Detail Route:** `/crm/opportunities/:id` -> `CrmOpportunityDetailPage.jsx`.
- **Tabs:** `Opportunity Details` and `Items`.
- **Opportunity Items Table:** `crm_opportunity_items` (`OpportunityItem` in `backend/app/crm/opportunity_item_model.py`).
  - Columns: `id`, `opportunity_id` (FK `crm_opportunities.id`, `CASCADE`), `service_id` (FK `crm_services.id`, `RESTRICT`), `quantity` (`Integer`, `>= 1`), `description` (nullable `Text`), `created_at`, `updated_at`, `created_by_id`, `updated_by_id`.
- **Service Isolation:** `OpportunityItemService` queries `crm_services` (`is_deleted=False`, `is_active=True` on add/update) and filters strictly by `opportunity_id`. No Price Lists, rates, taxes, or Quotation IDs are referenced.

### 5.2 Dedicated Quotations & Price Lists
- **Tables (`backend/app/crm/quotation_model.py`):**
  - `crm_price_lists` (`PriceList`) and `crm_price_list_items` (`PriceListItem`, unique `(price_list_id, service_id)`).
  - `crm_quotations` (`Quotation`, `QT-0001` via `CrmSequence("QUOTATION_MGMT")`, referencing `opportunity_id`, `account_id`, `price_list_id`).
  - `crm_quotation_items` (`QuotationItem`, referencing `quotation_id`, `service_id`, storing `service_name`, `description`, `quantity`, `rate`, `total_amount`, `sort_order`).
- **Calculation:** Server and UI compute `total_amount = quantity * rate`, sourcing `rate` from the active `PriceListItem` when `price_list_id` is selected.
- **Independence Verified:** Neither `QuotationDetailPage.jsx` nor `quotation_service.py` reads from or writes to `crm_opportunity_items`, and `CrmOpportunityDetailPage.jsx` never touches `crm_quotations` or `crm_quotation_items`.

### 5.3 Legacy Commercial / Proforma Invoice State
- **UI:** Retired from `App.jsx` and `CrmSidebar.jsx`; 5 legacy files preserved in `frontend/src/legacy/crm_commercial_reference/`.
- **Backend:** `OpportunityQuotation` (`crm_opportunity_quotations`), `ProformaInvoice` (`crm_proforma_invoices`), `ProformaInvoiceRevision`, `ProformaInvoiceItem`, `CommercialLifecycleService`, and `invoice_router.py` remain active. `crm_quotations` is **not** connected to `ProformaInvoice` or Opportunity stage automation (`PI Issued`).

---

## 6. Frontend Changes

- **New Pages & Services:**
  - `frontend/src/pages/crm/quotations/QuotationsListPage.jsx`
  - `frontend/src/pages/crm/quotations/QuotationDetailPage.jsx`
  - `frontend/src/pages/crm/catalogue/PriceListsPage.jsx`
  - `frontend/src/services/quotationService.js`
- **Modified Core Pages & Navigation:**
  - `frontend/src/App.jsx`: Added `/crm/quotations`, `/crm/quotations/new`, `/crm/quotations/:id`, `/crm/catalogue/price-lists`; removed `/crm/commercial`, `/crm/collateral`, `/crm/proforma-invoices/:id`, `/crm/opportunities/:id/quotations`, `/crm/opportunities/:oppId/quotations/:quotationId`.
  - `frontend/src/components/CrmSidebar.jsx` & `frontend/src/components/Breadcrumb.jsx`: Updated nav items and breadcrumb labels.
  - `frontend/src/pages/CrmOpportunityDetailPage.jsx`: Major refactor (+1,364/- lines in diff) for 2-tab layout, editable Details, Contacts card, Currency Master lookup, `actualCloseDate`, Opportunity Items tab, and removal of Account Details & Originating Lead Context cards.
  - `frontend/src/pages/crm/catalogue/MastersPage.jsx`: Added `Exchange Rate` column/input on Currencies tab.
  - `frontend/src/pages/CrmOpportunitiesPage.jsx`, `CrmOpportunityEditPage.jsx`, `OpportunityDetailModal.jsx`: Restricted `BUSINESS_AREAS` to `['Biogas', 'WWT']`.
  - `frontend/src/services/crmService.js`: Added Opportunity Items methods (`getOpportunityItems`, `addOpportunityItem`, `updateOpportunityItem`, `deleteOpportunityItem`).
- **Removed (Archived to `frontend/src/legacy/crm_commercial_reference/`):**
  - `CommercialWorkspacePage.jsx`, `QuotationFormPage.jsx`, `CollateralPage.jsx`, `InvoiceDetailPage.jsx`, `QuotationManagerModal.jsx`, `InvoicePreparationModal.jsx` (note: `CommercialWorkspacePage.jsx` was deleted without an archive copy in `legacy/`).
- **Unused Active-Tree Components:**
  - `frontend/src/components/crm/QuotationCatalogueSelector.jsx`
  - `frontend/src/modules/crm/components/{OpportunityDetailModal,OpportunityStageModal,QuickAccountModal,QuickContactModal}.jsx`
  - `frontend/src/pages/TodayBreakfastListPage.jsx`

---

## 7. Backend Changes

- **New Files (`backend/app/crm/`):**
  - `quotation_model.py`, `quotation_schema.py`, `quotation_service.py`, `quotation_router.py`
  - `opportunity_item_model.py`, `opportunity_item_schema.py`, `opportunity_item_service.py`
- **Modified Files:**
  - `backend/app/main.py`: Mounted `quotation_router` at `/api/v1/crm/quotation-management` and `/api/crm/quotation-management`.
  - `backend/app/models.py`: Registered `PriceList`, `PriceListItem`, `Quotation`, `QuotationItem`, `OpportunityItem`.
  - `backend/app/crm/catalogue_model.py`, `catalogue_schema.py`, `catalogue_service.py`, `catalogue_seed.py`: Added `exchange_rate > 0` on `Currency` (INR = `1.0`, USD = `83.5`, EUR = `90.0`).
  - `backend/app/crm/model.py`: Added `opportunity_additional_contacts` table, `Opportunity.currency_id` FK (`crm_currencies.id`), `currency_rel`, and `additional_contacts` relationship.
  - `backend/app/crm/schema.py`, `service.py`: Enforced `ALLOWED_OPPORTUNITY_BUSINESS_AREAS`, resolved `currencyId` and `additionalContactIds`, persisted/formatted `actualCloseDate`, `currencyName`, `currencySymbol`, `exchangeRate`, and `additionalContacts`.
  - `backend/app/crm/router.py`: Added Opportunity Items endpoints (`GET/POST /opportunities/{opportunity_id}/items`, `PUT/DELETE /opportunities/{opportunity_id}/items/{item_id}`).

---

## 8. Database and Migration Changes

- **Total Migration Files:** 41 in `backend/migrations/versions/`.
- **New Untracked Migrations (Branching from `z3a4b5c6d7e8`):**
  1. `a2b3c4d5e6f7_add_quotation_management_and_price_lists.py` -> Creates `crm_price_lists`, `crm_price_list_items`, `crm_quotations`, `crm_quotation_items`.
  2. `b3c4d5e6f7a8_add_crm_opportunity_items_table.py` -> Creates `crm_opportunity_items`.
  3. `c4d5e6f7a8b9_enforce_integer_quantity_on_opportunity_items.py` -> Alters `crm_opportunity_items.quantity` to `Integer` (`>= 1` on PostgreSQL; SQLite retains `> 0` check).
  4. `d5e6f7a8b9c0_crm_opportunity_currency_contacts_and_business_area.py` -> Adds `crm_currencies.exchange_rate`, `crm_opportunities.currency_id`, backfills currency codes, normalizes `business_area` to `WWT`, creates `crm_opportunity_additional_contacts`.
- **CRITICAL CONFLICT — Two Alembic Heads:**
  - **Head 1 (Committed):** `f5a6b7c8d9e0` (`... -> e4f5a6b7c8d9 -> f5a6b7c8d9e0_add_breakfast_temporary_requests_table.py`)
  - **Head 2 (Untracked):** `d5e6f7a8b9c0` (`z3a4b5c6d7e8 -> a2b3c4d5e6f7 -> b3c4d5e6f7a8 -> c4d5e6f7a8b9 -> d5e6f7a8b9c0`)
  - Because both branch from `z3a4b5c6d7e8`, `alembic upgrade head` fails with `Multiple head revisions are present`.

---

## 9. API Changes

### New Endpoints
- **Quotation Management (`/api/v1/crm/quotation-management` & `/api/crm/quotation-management`):**
  - `GET /price-lists`, `GET /price-lists/{price_list_id}` (`require_crm_read`)
  - `POST /price-lists`, `PUT /price-lists/{price_list_id}` (`crm.catalogue.manage`)
  - `GET /quotations`, `GET /quotations/{quotation_id}` (`require_crm_read`)
  - `POST /quotations`, `PUT /quotations/{quotation_id}` (`require_crm_quotation_write`)
- **Opportunity Items (`/api/v1/crm/opportunities/{opportunity_id}/items` & `/api/crm/...`):**
  - `GET /opportunities/{opportunity_id}/items` (`require_crm_read`)
  - `POST /opportunities/{opportunity_id}/items` (`require_crm_opportunity_write`)
  - `PUT /opportunities/{opportunity_id}/items/{item_id}` (`require_crm_opportunity_write`)
  - `DELETE /opportunities/{opportunity_id}/items/{item_id}` (`require_crm_opportunity_write`)

### Modified Endpoints & Schemas
- `GET/POST /api/v1/crm/catalogue/currencies`, `PUT /api/v1/crm/catalogue/currencies/{id}`: Now accept and return `exchangeRate` (`> 0`).
- `POST /api/v1/crm/opportunities`, `PUT/PATCH /api/v1/crm/opportunities/{opportunity_id}`, `POST /api/v1/crm/leads/{lead_id}/qualify`: Validate `businessArea` in `{"Biogas", "WWT"}`, accept/return `currencyId`, `additionalContactIds`, `additionalContacts`, `actualCloseDate`, `currencyName`, `currencySymbol`, and `exchangeRate`.

---

## 10. Configuration and Deployment Changes

- **No changes** to `.env.example`, `backend/.env.example`, `backend/.env.production.example`, `docker-compose.yml`, `docker-compose.staging.yml`, `backend/Dockerfile`, `frontend/Dockerfile`, `backend/migrate.sh`, `backend/start.sh`, `backend/requirements.txt`, or `frontend/package.json`.
- **Observed Config Details:**
  - `backend/app/core/config.py` enforces `validate_production_security()` (fail-closed on weak `JWT_SECRET` or privileged/missing `DATABASE_URL` in staging/prod).
  - `backend/app/core/database.py` verifies live `alembic_version` against all Alembic heads via `verify_alembic_schema()` at startup and blocks `init_db()` on PostgreSQL.
  - `docker-compose.staging.yml` runs `/app/migrate.sh` (`alembic upgrade head`) in a `release` profile container using `MIGRATION_DATABASE_URL`.
  - **Dev Proxy Mismatch:** `frontend/vite.config.js` proxies `/api` to `http://127.0.0.1:5001`, while `frontend/src/services/api.js` defaults dev `baseURL` to `http://localhost:5000/api` when `VITE_API_URL` is unset.

---

## 11. Known Issues and Errors

1. **[CRITICAL] Multiple Alembic Heads (`d5e6f7a8b9c0` & `f5a6b7c8d9e0`):** `alembic upgrade head` fails (`CommandError: Multiple head revisions are present`). Affects `backend/migrate.sh` and `test_sqlite_phase3_migrations_upgrade_and_downgrade_parity`.
2. **[HIGH] Failing Backend Test (`test_crm_phase4_pipeline.py::test_opportunity_update_fields`):** Sends legacy `"businessArea": "Wastewater Treatment (WWT)"`, returning HTTP `400` under the new `{"Biogas", "WWT"}` rule.
3. **[HIGH] Broken Navigation Links in `CrmOpportunityEditPage.jsx`:**
   - Lines 1071 & 1082 navigate to `/crm/opportunities/${id}/quotations` (route removed -> redirects to `/portal`).
   - Line 1175 navigates to `/crm/proforma-invoices/${inv.id}` (route removed -> redirects to `/portal`).
   - Line 1062 navigates to `/crm/quotations/${currentQuotation.id}` using a Phase 3 `OpportunityQuotation` ID from `invoiceService` while `QuotationDetailPage.jsx` queries `quotationService` (`/crm/quotation-management/quotations/${id}`), causing a 404.
4. **[MEDIUM] Missing Route for `PackagesPage.jsx` Edit Button:** `PackagesPage.jsx` line 225 navigates to `/crm/catalogue/packages/${rowId}/edit`, which is not registered in `App.jsx` (redirects to `/portal`).
5. **[MEDIUM] BMS Audit Trail Permission Mismatch:** `modules/bms/routes.jsx` & `navigation.js` gate `/bms/audit-logs` on `breakfast.view` (granted to `BMS_BF_MANAGER`), while backend `GET /audit-logs` requires `breakfast.audit.view` (excluded from `BMS_BF_MANAGER`), causing `403 Forbidden`.
6. **[LOW] Unprotected Price Lists Frontend Route:** `/crm/catalogue/price-lists` in `App.jsx` lacks `requiredPermission` / `requiredRole` wrapper (backend still enforces permissions).
7. **[LOW] Unwired Notifications UI & Backend:** `Header.jsx` bell button has no `onClick` handler and `NotificationService` is never invoked.
8. **[LOW] Dev API URL vs Vite Proxy Mismatch:** `frontend/src/services/api.js` defaults to port `5000` while `vite.config.js` proxies `/api` to `5001`.

---

## 12. Pending and Incomplete Work

1. **Quotation Management Lifecycle & PDF Export:** New `crm_quotations` has CRUD + Price List item calculation only; status transitions, approvals, revisions, email text, and PDF/HTML template rendering (preserved in `legacy/crm_commercial_reference/`) are not yet wired to `crm_quotations`.
2. **Proforma Invoices Replacement:** Old PI UI is retired; replacement PI workflow integrated with `crm_quotations` has not been designed or built yet.
3. **Inactive Portal Modules:** `MIS`, `LMS`, `IMS`, `LEAVE`, `DWR`, and `REPORTS` exist as `is_active=False` module records and `/status` stubs only.
4. **Entra ID SSO & Azure Blob Storage:** `EntraIDAuthAdapter.validate_entra_token()` returns `None` and `AzureBlobStorageProvider` raises `NotImplementedError`.
5. **Cleanup of Legacy Phase 3 Commercial Code:** `CrmOpportunityEditPage.jsx` Section 5 (`invoiceService`), unused imports in `router.py`/`catalogue_router.py`/`invoice_router.py`, and unused `QuotationCatalogueSelector.jsx` / `modules/crm/components/*Modal.jsx` remain in the tree.

---

## 13. Potential Regressions and Dependencies

- **Staging Deployment (`migrate.sh`):** Running `alembic upgrade head` in staging/CI will abort until the two Alembic heads are merged or re-parented.
- **SQLite vs PostgreSQL Migration Parity:** `c4d5e6f7a8b9` and `d5e6f7a8b9c0` skip/simplify `CheckConstraint` and `ForeignKey` alterations on SQLite; PostgreSQL integration tests (`RUN_PG_INTEGRATION_TESTS=1`) were skipped (`15 skipped`) in this local SQLite run and remain **Unknown** against live PostgreSQL for the 4 new migrations.
- **Legacy `Wastewater Treatment (WWT)` Callers:** Any external script, test, or un-migrated Lead/Account record passing `"Wastewater Treatment (WWT)"` to Opportunity create/update will now receive HTTP `400`.
- **Dual Quotation Services:** Modifying `CrmOpportunityEditPage.jsx` or `invoice_router.py` without migrating existing Phase 3 `crm_opportunity_quotations` / `crm_proforma_invoices` data could break historical commercial records.

---

## 14. Files Added, Modified and Deleted

- **Added (24 untracked files):**
  - Backend CRM: `backend/app/crm/opportunity_item_model.py`, `opportunity_item_schema.py`, `opportunity_item_service.py`, `quotation_model.py`, `quotation_router.py`, `quotation_schema.py`, `quotation_service.py`
  - Migrations: `backend/migrations/versions/a2b3c4d5e6f7_add_quotation_management_and_price_lists.py`, `b3c4d5e6f7a8_add_crm_opportunity_items_table.py`, `c4d5e6f7a8b9_enforce_integer_quantity_on_opportunity_items.py`, `d5e6f7a8b9c0_crm_opportunity_currency_contacts_and_business_area.py`
  - Backend Tests: `backend/tests/test_crm_opportunity_enhancements.py`, `test_crm_opportunity_items.py`, `test_crm_quotation_management.py`
  - Frontend Active: `frontend/src/pages/crm/catalogue/PriceListsPage.jsx`, `frontend/src/pages/crm/quotations/QuotationDetailPage.jsx`, `frontend/src/pages/crm/quotations/QuotationsListPage.jsx`, `frontend/src/services/quotationService.js`
  - Frontend Legacy Archive: `frontend/src/legacy/crm_commercial_reference/{README.md, components/InvoicePreparationModal.jsx, components/QuotationManagerModal.jsx, pages/CollateralPage.jsx, pages/InvoiceDetailPage.jsx, pages/QuotationFormPage.jsx}`
- **Modified (23 files):**
  - Backend: `backend/app/crm/{catalogue_model,catalogue_schema,catalogue_seed,catalogue_service,model,router,schema,service}.py`, `backend/app/{main,models}.py`, `backend/tests/conftest.py`
  - Frontend: `frontend/src/{App.jsx,components/Breadcrumb.jsx,components/CrmSidebar.jsx,modules/crm/components/OpportunityDetailModal.jsx,pages/CrmOpportunitiesPage.jsx,pages/CrmOpportunityDetailPage.jsx,pages/CrmOpportunityEditPage.jsx,pages/crm/catalogue/MastersPage.jsx,services/crmService.js}`, `frontend/src/__tests__/{crm_collateral_and_invoice_workflow.test.js,crm_lead_qualification_and_opportunity_fixes.test.js,crm_post_audit_components.test.mjs}`
- **Deleted (6 files):**
  - `frontend/src/components/crm/{InvoicePreparationModal,QuotationManagerModal}.jsx`
  - `frontend/src/pages/crm/collateral/{CollateralPage,InvoiceDetailPage}.jsx`
  - `frontend/src/pages/crm/commercial/{CommercialWorkspacePage,QuotationFormPage}.jsx`

---

## 15. Current Application Architecture

```text
REVY Portal
├── Backend (FastAPI + SQLAlchemy 2.0 + Alembic + PostgreSQL/SQLite)
│   ├── Core / Auth / RBAC: JWT + Global Roles (IT_ADMIN, DIRECTOR) + Module Roles
│   ├── BMS: Breakfast & Beverage tracking, Money Ledger, Holidays, Reports, Employees
│   ├── Users & Audit: Central User Management, append-only AuditLog
│   ├── CRM:
│   │   ├── Leads & Nurturing -> Accounts & Contacts -> Sales Funnel (Opportunities)
│   │   ├── Opportunity Items (crm_opportunity_items <-> crm_services) [Independent]
│   │   ├── Catalogue & Masters (Services, Packages, Categories, Currencies w/ exchange_rate, Tax)
│   │   ├── Quotation Management (crm_price_lists, crm_quotations <-> crm_quotation_items)
│   │   └── Legacy Phase 3 Commercial (crm_opportunity_quotations, crm_proforma_invoices)
│   └── Inactive Stubs: MIS, LMS, IMS, LEAVE, DWR, REPORTS, Notifications (partial), Files (local only)
└── Frontend (React 19 + Vite 8 + React Router 7 + Design System)
    ├── /portal -> CentralPortalPage (BMS, CRM, Users active; 6 modules disabled)
    ├── /bms/* -> BMSLayout + BMSSidebar + 15 pages
    ├── /user-management/* -> UserManagementLayout + UserManagementPage
    └── /crm/* -> CrmLayout + CrmSidebar
        ├── Dashboard, Leads, Sales Funnel (Opportunities + Details/Items tabs), Accounts, Contacts
        ├── Quotations (/crm/quotations/*), Price Lists (/crm/catalogue/price-lists)
        ├── Catalogue (Services, Packages, Categories, Masters), Settings, User Hub, Audit Logs
        └── Legacy Reference Archive (frontend/src/legacy/crm_commercial_reference/, unrouted)
```

---

## 16. Recommended Next Steps (Separated from Existing Implementation)

1. **Resolve Alembic Multi-Head Branch Split (Priority 1):** Merge `f5a6b7c8d9e0` and `d5e6f7a8b9c0` with `alembic merge heads` (or re-parent `a2b3c4d5e6f7` onto `f5a6b7c8d9e0`) so `alembic upgrade head` and `migrate.sh` succeed cleanly.
2. **Update `test_crm_phase4_pipeline.py`:** Change `"Wastewater Treatment (WWT)"` in `test_opportunity_update_fields` to `"WWT"` (and add a negative test if desired) so the full backend suite passes 100%.
3. **Fix Dangling Frontend Routes:** Remove or update the retired `/quotations` and `/proforma-invoices` links in `CrmOpportunityEditPage.jsx`, and either register `/crm/catalogue/packages/:id/edit` in `App.jsx` or point `PackagesPage.jsx` to `/crm/catalogue/packages/:id`.
4. **Run PostgreSQL Staging Integration Tests:** Execute `RUN_PG_INTEGRATION_TESTS=1` against an isolated PostgreSQL instance to verify migrations `a2b3c4d5e6f7`–`d5e6f7a8b9c0` and PG triggers.
5. **Plan Phase 2 of Quotation & Proforma Invoice Redesign:** Define status lifecycle, PDF generation (reusing `legacy/crm_commercial_reference/` templates), and Proforma Invoice integration on top of `crm_quotations`, then decommission obsolete Phase 3 `OpportunityQuotation` endpoints once data is migrated.
