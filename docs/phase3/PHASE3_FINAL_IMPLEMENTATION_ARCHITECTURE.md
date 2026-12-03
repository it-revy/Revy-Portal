# PHASE 3: FINAL IMPLEMENTATION ARCHITECTURE & DEPLOYMENT READINESS REVIEW

**Document ID:** `PHASE3_FINAL_IMPLEMENTATION_ARCHITECTURE.md`  
**Phase:** Phase 3 — Security-Corrected Pre-Wave 1 Technical Architecture (Documentation Only; **Wave 1 ON HOLD**)  
**Database Snapshot Anchor:** `P3-T00-PRE` **COMPLETE** (`neondb`, PG `18.7`, Alembic `a4b5c6d7e8f9`)

---

## 1. Complete Database Role Permission Matrix (`71` Tables Total)

### 1.1 Object Ownership, Schemas, Sequences, Functions & RLS Summary

| Privilege Dimension | `revy_migration_owner` (DDL & Release Owner) | `revy_app_user` (Least-Privilege Runtime Role) | Source / Architecture Justification |
|---|---|---|---|
| **Role Attributes** | `LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE NOBYPASSRLS NOREPLICATION` (migration/release role; never configured in FastAPI runtime `.env`) | `LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE NOBYPASSRLS NOREPLICATION INHERIT` (must NOT belong to `neon_superuser` or own any object) | Eliminates `neondb_owner` (`neon_superuser` + `rolbypassrls = True` + table owner) bypass risk |
| **Schema (`public`)** | `OWNER` / `USAGE, CREATE` | **`USAGE` ONLY** (`REVOKE CREATE ON SCHEMA public FROM revy_app_user, PUBLIC`) | Prevents runtime `create_all()` DDL or temp object shadowing in `public` |
| **Table Ownership (`71` tables)** | Owns **100%** of tables (`70` SQLAlchemy tables + `alembic_version`) | Owns **ZERO** tables | Required so PostgreSQL `REVOKE` and `current_user` checks bind `revy_app_user` |
| **PostgreSQL Sequences** | Owner (currently **0** PG `CREATE SEQUENCE` / `SERIAL` objects exist; PKs use Python `uuid4()` and counters use relational `crm_sequences`) | No sequence grants needed currently; if any PG sequence is ever added, `USAGE, SELECT` only (`REVOKE ALTER`) | Verified `Select-String` across `backend/app` and `backend/migrations`: `0` PG `SERIAL`/`CREATE SEQUENCE` objects |
| **Functions (`fn_activate_quotation`, `fn_deactivate_quotation`, `fn_reconcile_deactivate_pi`)** | Owner (`SECURITY DEFINER`, locked `SET search_path = pg_catalog, "<validated_schema>"` — no raw `<schema>` placeholder) | `REVOKE ALL FROM PUBLIC`; `GRANT EXECUTE ... TO revy_app_user` (guarded cleanly when `revy_app_user` exists); trigger functions (`prevent_audit_log_mutation`, `fn_trg_*`) not granted | Allows controlled Draft→Activated, Activated→Deactivated, and `CRM_ADMIN` orphaned-PI reconcile deactivation (`DEC-06`) under owner context with zero `search_path` hijack |
| **Row-Level Security (`RLS`)** | Not configured (`0` RLS policies in codebase or migrations) | N/A (`NOBYPASSRLS` enforced so future RLS cannot be bypassed) | Verified `0` RLS definitions in `backend/app/`; access scoping enforced via FastAPI RBAC + RBAC dependencies |

### 1.2 Complete 71-Table Source-Justified Privilege Matrix

Under **`revy_migration_owner`**, all 71 tables carry **`OWNER` (`ALL PRIVILEGES`)**. Below is the exact **`revy_app_user`** runtime privilege grant justified by inspected calls in `backend/app/`:

#### Group A — Alembic, Auth, Roles, Modules, Employees & Notifications (`14` Tables)

| # | Table | `revy_app_user` Grants | Exact Source Justification (`backend/app/...`) |
|---|---|---|---|
| 1 | `alembic_version` | **`SELECT` ONLY** | Startup read-only `verify_alembic_schema()` check (`REVOKE INSERT, UPDATE, DELETE`) |
| 2 | `users` | `SELECT, INSERT, UPDATE` | `users/service.py:187`, `init_modules.py:394`; `users/router.py:84` soft-deletes (`is_hard_deleted`/`status`), zero hard `DELETE` |
| 3 | `roles` | `SELECT, INSERT, UPDATE` *(target runtime; remove `init_roles.py:149` legacy `CEO` `db.delete` before tightening)* | `init_roles.py:114,138`, `employees/repository.py:98-114`; `db.delete(ceo_role)` at `init_roles.py:149` is a retired-role one-time cleanup broader than ongoing runtime needs |
| 4 | `permissions` | `SELECT, INSERT, UPDATE` | `init_roles.py:31,97` upserts permissions; zero `DELETE` |
| 5 | `role_permissions` | `SELECT, INSERT, DELETE` | `init_roles.py:120,151`, `init_modules.py:368` secondary association replacement |
| 6 | `user_roles` | `SELECT, INSERT, DELETE` | `init_roles.py:145`, `init_modules.py:360,367` secondary association replacement |
| 7 | `modules` | `SELECT, INSERT, UPDATE` | `init_modules.py:99`; zero `DELETE` |
| 8 | `module_roles` | `SELECT, INSERT, UPDATE` | `init_modules.py:167,378`; zero `DELETE` |
| 9 | `module_role_permissions` | `SELECT, INSERT, DELETE` | `init_modules.py` `ModuleRole.permissions` association sync |
| 10 | `user_module_memberships` | `SELECT, INSERT, UPDATE, DELETE` | `init_modules.py:344,408`, `employees/service.py:192`, `modules/service.py:174`, `crm/service.py:453` (`db.delete`) |
| 11 | `departments` | **`SELECT` ONLY** *(tightened from prior `INSERT, UPDATE` draft)* | `employees/model.py:11`, `employees/repository.py:4`; zero runtime `INSERT`/`UPDATE`/`DELETE` callers exist in `backend/app/` |
| 12 | `employees` | `SELECT, INSERT, UPDATE` | `employees/service.py:227`, `modules/service.py:240`; `employees/router.py:160` soft-deactivates |
| 13 | `notifications` | `SELECT, INSERT, UPDATE` | `notifications/repository.py:32,44` (`mark_read`); zero `DELETE` |
| 14 | `files` | **`SELECT` ONLY** *(add `INSERT` only if DB metadata uploads added later)* | `files/model.py:9` metadata model exists; zero write paths observed in `backend/app/files/` |

#### Group B — Audit Log (`1` Table)

| # | Table | `revy_app_user` Grants | Exact Source Justification (`backend/app/...`) |
|---|---|---|---|
| 15 | `audit_logs` | **`SELECT, INSERT` ONLY** (**`REVOKE UPDATE, DELETE`**; critical lifecycle actions restricted via DB trigger/provenance) | `audit/repository.py:45`, `audit/router.py:21`; `trg_audit_logs_append_only` (`REVOKE UPDATE, DELETE`) guarantees immutability only — authenticity requires `SECURITY DEFINER` + server-side `BEFORE INSERT` provenance guards (Sec. 1.7) |

#### Group C — Breakfast Management & Beverages (`14` Tables)

| # | Table | `revy_app_user` Grants | Exact Source Justification (`backend/app/breakfast/...`) |
|---|---|---|---|
| 16 | `breakfast_settings` | `SELECT, INSERT, UPDATE` | `settings_router.py:78,107` |
| 17 | `breakfast_reasons` | `SELECT, INSERT, UPDATE` | `settings_router.py:177` |
| 18 | `breakfast_non_participation_periods` | `SELECT, INSERT, UPDATE` | `breakfast/router.py:928` |
| 19 | `breakfast_daily_entries` | `SELECT, INSERT, UPDATE` | `breakfast/router.py:1470` |
| 20 | `breakfast_temporary_requests` | `SELECT, INSERT, UPDATE` | `breakfast/router.py:520,695` (`router.py:842` updates `status='CANCELLED'`, zero `DELETE`) |
| 21 | `breakfast_fund_requests` | `SELECT, INSERT, UPDATE` | `money_service.py:468` |
| 22 | `breakfast_money_transactions` | `SELECT, INSERT, UPDATE` | `money_service.py:104-417` |
| 23 | `breakfast_records` | `SELECT, INSERT, UPDATE, DELETE` | `breakfast/router.py:597,725,967,1229,2211,2312,2450` (`db.delete`) |
| 24 | `breakfast_additional_orders` | `SELECT, INSERT, UPDATE, DELETE` | `breakfast/router.py:1610,1773` (`db.delete`) |
| 25 | `breakfast_orders` | `SELECT, INSERT, UPDATE, DELETE` | `order_router.py:136,206` (`db.delete`) |
| 26 | `breakfast_order_items` | `SELECT, INSERT, UPDATE, DELETE` | `order_router.py:164,205` (`.delete()`) |
| 27 | `public_holidays` | `SELECT, INSERT, UPDATE, DELETE` | `holiday_router.py:66,100` (`db.delete`) |
| 28 | `bms_beverages` | `SELECT, INSERT, UPDATE` | `beverage_service.py:58` (soft deactivation) |
| 29 | `bms_beverage_entries` | `SELECT, INSERT, UPDATE` | `beverage_service.py:223,442` (`beverage_router.py:281` soft-deletes) |

#### Group D — CRM Core Pipeline, Contacts, Leads, Opportunities & Fulfillment (`19` Tables)

| # | Table | `revy_app_user` Grants | Exact Source Justification (`backend/app/crm/...`) |
|---|---|---|---|
| 30 | `accounts` | `SELECT, INSERT, UPDATE` | `crm/service.py:1092,3340,4078`; no hard `DELETE`; `ON DELETE RESTRICT` from PIs & Opportunities |
| 31 | `contacts` | `SELECT, INSERT, UPDATE` | `crm/service.py:1604,3455,4097`; no `DELETE` |
| 32 | `leads` | `SELECT, INSERT, UPDATE` | `crm/service.py:2012`; no `DELETE` |
| 33 | `lead_requirement_types` | `SELECT, INSERT, UPDATE, DELETE` | `crm/service.py:2180-2182` (`.delete()` + re-insert on lead update) |
| 34 | `lead_contact_methods` | `SELECT, INSERT, UPDATE, DELETE` | `crm/service.py:2186-2188` (`.delete()` + re-insert on lead update) |
| 35 | `lead_additional_contacts` | `SELECT, INSERT, UPDATE, DELETE` | `crm/model.py:120` secondary lead contact collection updates |
| 36 | `lead_communications` | `SELECT, INSERT, UPDATE` | `crm/service.py:2374,3798,5964,6089`, `nurturing_service.py:418,747,864`; zero `DELETE` |
| 37 | `crm_lead_nurturing` | `SELECT, INSERT, UPDATE` | `nurturing_service.py:198` |
| 38 | `crm_nurturing_activities` | `SELECT, INSERT, UPDATE` | `nurturing_service.py:218,461,504,778` |
| 39 | `crm_opportunities` | `SELECT, INSERT, UPDATE` | `crm/service.py:3558,4009`; protected from `DELETE` by `ON DELETE RESTRICT` from PIs |
| 40 | `crm_opportunity_stage_history` | **`SELECT, INSERT` ONLY** | `crm/service.py:188` append-only history log |
| 41 | `crm_milestones` | `SELECT, INSERT, UPDATE, DELETE` | `crm/service.py:4996,5132` (`db.delete`) |
| 42 | `crm_consulting_engagements` | `SELECT, INSERT, UPDATE` | `crm/service.py:4856,6255,6448` |
| 43 | `crm_sample_submissions` | `SELECT, INSERT, UPDATE` | `crm/service.py:4874,6297,6495` |
| 44 | `crm_sample_tests` | `SELECT, INSERT, UPDATE` | `crm/service.py:6288,6487` |
| 45 | `crm_testing_charges` | `SELECT, INSERT, UPDATE` | `crm/service.py:6377,6581` |
| 46 | `crm_product_transactions` | `SELECT, INSERT, UPDATE` | `crm/service.py:4895,6416,6619` |
| 47 | `crm_idempotency_records` | `SELECT, INSERT, UPDATE` | `crm/service.py:1838-1870` |
| 48 | `crm_sequences` | `SELECT, INSERT, UPDATE` | `crm/service.py:135`, `catalogue_service.py:137`, `invoice_service.py:364` (`with_for_update()`) |

#### Group E — CRM Catalogue, Pricing, Taxes & Settings (`18` Tables)

| # | Table | `revy_app_user` Grants | Exact Source Justification (`backend/app/crm/...`) |
|---|---|---|---|
| 49 | `crm_service_categories` | `SELECT, INSERT, UPDATE` | `catalogue_service.py:199` (soft-deletes via `is_deleted`) |
| 50 | `crm_billing_units` | `SELECT, INSERT, UPDATE` | `catalogue_service.py:289` |
| 51 | `crm_reporting_units` | `SELECT, INSERT, UPDATE` | `catalogue_service.py:332` |
| 52 | `crm_sample_types` | `SELECT, INSERT, UPDATE` | `catalogue_service.py:376` |
| 53 | `crm_testing_methods` | `SELECT, INSERT, UPDATE` | `catalogue_service.py:420` |
| 54 | `crm_currencies` | `SELECT, INSERT, UPDATE` | `catalogue_service.py:459-506` |
| 55 | `crm_tax_configurations` | `SELECT, INSERT, UPDATE` | `catalogue_service.py:539` |
| 56 | `crm_tax_rates` | `SELECT, INSERT, UPDATE, DELETE` | `catalogue_service.py:571` (`TaxRate.delete()` on update) |
| 57 | `crm_services` | `SELECT, INSERT, UPDATE` | `catalogue_service.py:728,930` (`is_deleted`) |
| 58 | `crm_service_price_history` | **`SELECT, INSERT` ONLY** | `catalogue_service.py:740,845` append-only history |
| 59 | `crm_service_sample_types` | `SELECT, INSERT, UPDATE, DELETE` | `catalogue_service.py:862` (`.delete()` + re-insert) |
| 60 | `crm_service_testing_methods` | `SELECT, INSERT, UPDATE, DELETE` | `catalogue_service.py:870` (`.delete()` + re-insert) |
| 61 | `crm_service_reporting_parameters` | `SELECT, INSERT, UPDATE, DELETE` | `catalogue_service.py:890` (`.delete()` + re-insert) |
| 62 | `crm_packages` | `SELECT, INSERT, UPDATE` | `catalogue_service.py:1021` |
| 63 | `crm_package_versions` | `SELECT, INSERT, UPDATE` | `catalogue_service.py:1035,1099,1111` |
| 64 | `crm_package_components` | **`SELECT, INSERT` ONLY** | `catalogue_service.py:1046,1121` immutable per version |
| 65 | `crm_package_addon_configurations` | **`SELECT, INSERT` ONLY** | `catalogue_service.py:1061,1135` immutable per version |
| 66 | `crm_company_settings` | `SELECT, INSERT, UPDATE` | `invoice_service.py:150,210,275,315` |

#### Group F — Commercial Quotations & Proforma Invoices (`5` Tables — Phase 3 Protected)

| # | Table | `revy_app_user` Grants | Exact Source Justification & Trigger Protection |
|---|---|---|---|
| 67 | `crm_opportunity_quotations` | `SELECT`, `INSERT` (strict `Draft`-only `BEFORE INSERT` trigger + `CHECK` + safe `DEFAULT`s); **column-restricted `UPDATE`** (`Draft` fields only); **`REVOKE UPDATE`** on protected cols; **`REVOKE DELETE`** | Column `REVOKE UPDATE` does **not** protect `INSERT`; `trg_quotation_insert_guard` forces `status='Draft'`, `is_active=false`, `0` totals, and `NULL` activation/deactivation/snapshot metadata (Sec. 1.5); `Draft->Activated` & `Activated->Deactivated` exclusively via `fn_activate_quotation` / `fn_deactivate_quotation` |
| 68 | `crm_opportunity_quotation_items` | `SELECT, INSERT, UPDATE, DELETE` | `catalogue_service.py:1370-1856`; DB trigger `trg_quotation_item_immutable` rejects non-`Draft` mutations (`42501`) |
| 69 | `crm_proforma_invoices` | **`SELECT` ONLY** (**`REVOKE INSERT, UPDATE, DELETE`**) | `DEC-02` forbids direct PI writes; `fn_activate_quotation`, `fn_deactivate_quotation`, and `fn_reconcile_deactivate_pi` perform atomic `ACTIVATION`/deactivation writes + `trg_pi_master_immutable` |
| 70 | `crm_proforma_invoice_revisions` | **`SELECT` ONLY** (**`REVOKE INSERT, UPDATE, DELETE`**) | Immutable PI revision snapshots; `trg_pi_revision_immutable` |
| 71 | `crm_proforma_invoice_items` | **`SELECT` ONLY** (**`REVOKE INSERT, UPDATE, DELETE`**) | Immutable PI line items; `trg_pi_item_immutable` |

### 1.3 Operations That Will Intentionally Fail Under `revy_app_user`
1. **Legacy Direct PI Endpoints (`42501`):** `invoice_service.py:683` (`POST /proforma-invoices`), `invoice_service.py:833` (`POST .../revisions`), and `invoice_service.py:979` (`PUT /proforma-invoices/{id}`) fail with PostgreSQL permission denied — by design (`P3-RISK-01`: legacy code must not run against `e4f5a6b7c8d9`; Wave 4 retires those endpoints).
2. **Legacy Direct Quotation Lifecycle Transitions (`42501`):** `crm/service.py:5596,5649,5657` updating `status`/`is_active` directly without `fn_activate_quotation`/`fn_deactivate_quotation` fail `REVOKE UPDATE (status, ...)` and `trg_quotation_immutable`.
3. **Pre-Activated or Forged Quotation `INSERT` (`42501`):** Current `OpportunityQuotation.is_active` (`crm/model.py:753`) still defaults to `True` in un-migrated app ORM code; under `d3e4f5a6b7c8` + `e4f5a6b7c8d9`, any `INSERT` with `is_active = true`, `status <> 'Draft'`, non-zero totals, or non-null activation/deactivation/snapshot metadata fails immediately.
4. **Runtime `Base.metadata.create_all()` If Missing Tables Exist (`42501`):** Missing tables at FastAPI boot fail on `REVOKE CREATE ON SCHEMA public`.
5. **Legacy `roles` `db.delete(ceo_role)` (`42501` once tightened):** Removing `DELETE ON roles` requires migrating `CEO -> DIRECTOR` cleanup out of `init_roles.py:149`.
6. **Destructive Tampering (`42501`):** Direct `UPDATE`/`DELETE` on `audit_logs`, `crm_proforma_invoices*`, `alembic_version`, or locked `Activated`/`Deactivated` quotation items.

### 1.4 Runtime Compatibility Audit (Cascades, Relationships, Bulk Ops & Integration Plan)
1. **ORM `cascade="all, delete-orphan"` & Foreign-Key `ondelete="CASCADE"` Verification:**
   - **Safe Child/Association Deletions Requiring `DELETE` Grant:** `role_permissions` (`init_roles.py:120,151`, `init_modules.py:368`), `user_roles` (`init_roles.py:145`, `init_modules.py:360,367`, `users/service.py:185,287`), `module_role_permissions` (`init_modules.py`), `user_module_memberships` (`crm/service.py:453`), `lead_additional_contacts` (`crm/model.py:120`), `lead_requirement_types` & `lead_contact_methods` (`crm/service.py:2180,2186`), `crm_tax_rates` (`catalogue_service.py:571`), `crm_service_sample_types` / `crm_service_testing_methods` / `crm_service_reporting_parameters` (`catalogue_service.py:862,870,890`), `crm_opportunity_quotation_items` (`catalogue_service.py:1682,1856` — Draft only), `crm_milestones` (`crm/service.py:5132`), and BMS `breakfast_records`, `breakfast_additional_orders`, `breakfast_orders`, `breakfast_order_items`, `public_holidays`.
   - **Guarded Parent Cascades:** Models declare `cascade="all, delete-orphan"` / child `ondelete="CASCADE"` on `Account.contacts`, `Opportunity.quotations`/`stage_history`, `Service.price_history`, `Package.versions`, `PackageVersion.components`/`addon_configurations`, `ProformaInvoice.revisions`, `ProformaInvoiceRevision.items`, `User.employee`/`module_memberships`, and `Module.roles`/`memberships`. Because `revy_app_user` holds **no `DELETE`** on any of those parents (or on append-only child tables), any accidental ORM parent deletion raises `42501` instead of wiping child data, and `e4f5a6b7c8d9` converts `crm_proforma_invoices` FKs to `ON DELETE RESTRICT`.
   - **Bulk `UPDATE` Queries Verified Compatible:** `Currency.is_default = False` (`catalogue_service.py:471,497`), `PackageVersion.is_active = False` (`catalogue_service.py:1099`), `Contact.is_primary = False` (`crm/service.py:1584,1699`), `ServiceCategory`/`Service` updates (`catalogue_seed.py:191,291`).
2. **Mandatory `revy_app_user` Integration Test Suite (Post-Waves 2–6 Compatibility Gate — Zero Broad Privilege Relaxation):**
   - `RT-ROLE-01` (**Auth & Startup**): Boot check `verify_alembic_schema()`, `ensure_roles_and_permissions()`, `ensure_modules_and_memberships()` (`role_permissions`/`user_roles`/`module_role_permissions` sync), login/JWT auth under `revy_app_user`.
   - `RT-ROLE-02` (**Users & Employees**): Create/update/soft-deactivate users & BMS employees (`SELECT`/`INSERT`/`UPDATE` without hard `DELETE`).
   - `RT-ROLE-03` (**BMS Workflows**): Records, orders (`breakfast_order_items` `.delete()`), holidays (`DELETE`), daily entries, temp requests, money transactions/fund requests, beverage soft-deletes.
   - `RT-ROLE-04` (**CRM Core & Fulfillment**): Lead CRUD + `lead_requirement_types`/`lead_contact_methods`/`lead_additional_contacts` replacement, Account/Contact/Opportunity/Nurturing/Communication CRUD, Milestones create/delete, Consulting/Sample/Testing/Product fulfillment, and `ON DELETE RESTRICT` failure when deleting PI-linked Account/Opportunity.
   - `RT-ROLE-05` (**Catalogue & Tax**): Categories, Units, Sample/Method/Currency CRUD, TaxConfig update (`crm_tax_rates.delete()`), Service update (mapping `.delete()` + append-only `crm_service_price_history` untouched), Package & Version creation.
   - `RT-ROLE-06` (**Quotations, PIs & Controlled Functions**): Draft quotation create/edit/item CRUD, negative `INSERT`/bypass/PI DML tests (`42501`), and `fn_activate_quotation` / `fn_deactivate_quotation` execution (`GRANT EXECUTE`).
   - `RT-ROLE-07` (**Audit & RBAC**): Standard `AuditService.log()` `INSERT` + `CRM_ADMIN`-only `GET /crm/audit-logs`, `UPDATE`/`DELETE` `audit_logs` rejected `42501`, and forged critical lifecycle audit event rejected.

### 1.5 Quotation `INSERT` Security Specification (`crm_opportunity_quotations`)

Column-level `REVOKE UPDATE (...)` does **NOT** restrict `INSERT` in PostgreSQL. Moreover, [crm/model.py:753](file:///c:/Users/kavav/OneDrive/Desktop/REVY/Revy_Portal/backend/app/crm/model.py#L753) currently defines `is_active = Column(..., default=True)`, and ORM `session.add(...)` explicitly supplies default columns on `INSERT`. Therefore, Migration 3 (`d3e4f5a6b7c8`) + Migration 4 (`e4f5a6b7c8d9`) must enforce `Draft`-only `INSERT` integrity via **table defaults + `CHECK` constraints + a `BEFORE INSERT` trigger (`trg_quotation_insert_guard`)** (preserving existing historical rows cleanly):

1. **Mandatory Column Defaults (`d3e4f5a6b7c8`):**
   - `status VARCHAR(50) NOT NULL DEFAULT 'Draft'` (after `d3e4f5a6b7c8` normalizes any legacy pre-existing statuses safely prior to adding `CHECK` constraints)
   - `is_active BOOLEAN NOT NULL DEFAULT false` (overriding legacy `true` default in `crm/model.py:753`)
   - Commercial & tax totals (`amount`, `subtotal`, `cgst_amount`, `sgst_amount`, `igst_amount`, `total_tax`, `discount_amount`) `DEFAULT 0.00` (existing pre-migration row totals remain untouched per `PHASE2_MIGRATION_PLAN.md:192`; new Draft `INSERT` `0.00` + `NULL` `address_snapshot` enforcement is handled at runtime by `trg_quotation_insert_guard` in `e4f5a6b7c8d9`)
   - Lifecycle/snapshot metadata (`address_snapshot`, `activated_at`, `activated_by_id`, `activation_idempotency_key`, `approved_at`, `approved_by_id`, `deactivated_at`, `deactivated_by_id`, `deactivation_reason`) `DEFAULT NULL`
2. **Mandatory `CHECK` Constraints:**
   - `ck_opp_quote_status_valid`: `CHECK (status IN ('Draft', 'Activated', 'Deactivated'))`
   - `ck_opp_quote_draft_lifecycle_clean`:
     ```sql
     CHECK (
         status <> 'Draft' OR (
             is_active = false
             AND activated_at IS NULL
             AND activated_by_id IS NULL
             AND activation_idempotency_key IS NULL
             AND deactivated_at IS NULL
             AND deactivated_by_id IS NULL
             AND deactivation_reason IS NULL
         )
     )
     ```
   - `ck_opp_quote_active_consistency`: `CHECK ((status = 'Activated' AND is_active = true) OR (status <> 'Activated' AND is_active = false))`
3. **`BEFORE INSERT` Trigger (`trg_quotation_insert_guard` in `e4f5a6b7c8d9`):**
   - Fires `BEFORE INSERT ON crm_opportunity_quotations FOR EACH ROW` (applies unconditionally to runtime inserts since `fn_activate_quotation` only transitions existing `Draft` rows via `UPDATE`):
     - Rejects (`SQLSTATE 42501`) if `NEW.status IS DISTINCT FROM 'Draft'` or `NEW.is_active IS DISTINCT FROM false` (blocks pre-activated or deactivated inserts and `is_active = true` Drafts).
     - Rejects (`42501`) if ANY of `activated_at`, `activated_by_id`, `activation_idempotency_key`, `approved_at`, `approved_by_id`, `deactivated_at`, `deactivated_by_id`, `deactivation_reason`, or `address_snapshot` is `NOT NULL`.
     - Rejects (`42501`) if ANY financial total (`amount`, `subtotal`, `cgst_amount`, `sgst_amount`, `igst_amount`, `total_tax`, `discount_amount`) `<> 0` — ensuring Draft inserts never store pre-trusted financial/tax calculations (`fn_activate_quotation()` always recomputes and freezes totals and `address_snapshot` server-side from canonical line items, tax tables, and Account addresses during `Draft -> Activated`).
4. **Negative `INSERT` Verification Cases (`DB-IMM-Q-INS-01`..`06`):**
   - Attempt `INSERT` with `status = 'Activated'` → `42501` / `CHECK`.
   - Attempt `INSERT` with `status = 'Deactivated'` → `42501` / `CHECK`.
   - Attempt `INSERT` with `status = 'Draft', is_active = true` → `42501` / `CHECK`.
   - Attempt `INSERT` supplying `activated_at`, `activated_by_id`, `activation_idempotency_key`, `approved_by_id`, `deactivated_at`, `deactivated_by_id`, or `deactivation_reason` → `42501`.
   - Attempt `INSERT` supplying non-null `address_snapshot` or non-zero `amount`/`subtotal`/`total_tax`/`cgst_amount`/`sgst_amount`/`igst_amount`/`discount_amount` → `42501`.
   - Positive default check: `INSERT` omitting `status`/`is_active`/totals sets `status = 'Draft'`, `is_active = false`, `0.00` totals cleanly.

### 1.6 Concrete `SECURITY DEFINER` Search-Path Generation Design (`fn_activate_quotation`, `fn_deactivate_quotation`, `fn_reconcile_deactivate_pi`)

The notation `SET search_path = pg_catalog, <schema>` is strictly a design placeholder and must **never** appear verbatim in DDL, nor may functions hardcode `public` or rely on caller `search_path`:

1. **Migration-Time Target Schema Resolution & Safe Identifier Quoting (`e4f5a6b7c8d9`):**
   - Capture active schema deterministically from the migration transaction:
     ```python
     target_schema = op.get_bind().execute(sa.text("SELECT current_schema()")).scalar_one()
     if not target_schema or not re.fullmatch(r"^(public|test_p3_[0-9a-f]{12})$", target_schema):
         raise RuntimeError(f"Unsafe or unsupported target schema for SECURITY DEFINER DDL: {target_schema!r}")
     q_schema = '"' + target_schema.replace('"', '""') + '"'
     ```
     *(Rejects `None`, `pg_catalog`, `pg_temp*`, `information_schema`, or unapproved schema names cleanly before emitting DDL.)*
2. **Schema-Locked Function Headers & Fully Qualified Sensitive Table References:**
   - Function headers set **`SET search_path = pg_catalog, {q_schema}`** (`pg_catalog` first so built-ins like `now()`, `hashtext()`, `pg_advisory_xact_lock` resolve safely without shadowing; target schema second; **`pg_temp` and foreign schemas completely excluded**).
   - Inside `fn_activate_quotation(...)`, `fn_deactivate_quotation(...)`, and `fn_reconcile_deactivate_pi(...)`, every sensitive table access (`crm_opportunities`, `crm_opportunity_quotations`, `crm_opportunity_quotation_items`, `crm_proforma_invoices`, `crm_proforma_invoice_revisions`, `crm_proforma_invoice_items`, `crm_sequences`, `crm_tax_configurations`, `crm_tax_rates`, `accounts`, `crm_company_settings`, `audit_logs`) is explicitly qualified as **`{q_schema}."<table>"`** so isolated `test_p3_<hex_run_id>` tests hit only `test_p3_<hex_run_id>` tables and shared/prod runs hit only `public` tables with zero runtime reliance on `search_path`.
3. **Explicit Ownership & Conditional Execution Privileges (Applied Inside `e4f5a6b7c8d9`):**
   - Functions are created with `SECURITY DEFINER` and `REVOKE ALL ON FUNCTION ... FROM PUBLIC` unconditionally.
   - `OWNER TO "revy_migration_owner"` and `GRANT EXECUTE ... TO "revy_app_user"` execute inside `DO $$ ... IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = ...) THEN ... END IF; END $$;` blocks so `e4f5a6b7c8d9` runs cleanly both in isolated `test_p3_<hex_run_id>` schemas (before Neon role provisioning) and in two-role shared/production deployments without modifying Neon roles unexpectedly.
   - Inside `trg_quotation_immutable` and the `audit_logs` `BEFORE INSERT` provenance guard: when `revy_app_user` exists (or when `current_user <> schema_owner`), direct lifecycle transitions & critical audit inserts raise `42501`; single-role `neondb_owner` dev limitations remain explicitly logged per Sec. 3.1.
4. **Search-Path Security Verification Tests (`DB-IMM-Q-SP-01`..`04`):**
   - **`SP-01` (`pg_proc` Inspection):** Verify `prosecdef = true` and `proconfig` equals `{'search_path=pg_catalog, ' || current_schema()}` for both functions, zero `PUBLIC` execute privileges, and expected owner.
   - **`SP-02` (Isolation With Caller `search_path = public`):** Inside `test_p3_<hex_run_id>`, call functions while caller session `search_path` is explicitly reset to `public` — verify mutations occur exclusively in `test_p3_<hex_run_id>` and `0` rows/objects change in `public`.
   - **`SP-03` (`pg_temp` Shadow Table Spoof Test):** `revy_app_user` creates `CREATE TEMP TABLE crm_proforma_invoices (...)` & `TEMP TABLE audit_logs (...)`, sets `SET search_path = pg_temp, ...`, and invokes `fn_activate_quotation` — verify temp tables remain empty/ignored and canonical schema records commit intact.
   - **`SP-04` (Unauthorized Caller `PUBLIC` Test):** Unprivileged role lacking `EXECUTE` grant invoking `fn_activate_quotation` / `fn_deactivate_quotation` fails immediately with `42501`.

### 1.7 Audit Log Authenticity vs. Append-Only Integrity (`audit_logs`)

- **Critical Distinction:** `trg_audit_logs_append_only` (`BEFORE UPDATE OR DELETE`) + `REVOKE UPDATE, DELETE` guarantees **immutability after write** (append-only storage), **NOT event authenticity at `INSERT` time**. Because `revy_app_user` holds direct `INSERT ON audit_logs` for normal application audit events, append-only protection alone **does not prevent** a compromised client holding `revy_app_user` DB credentials from inserting fabricated `audit_logs` rows (spoofed `actor_user_id`, `application`, `action`, or `target_record_id`).
- **Layered Provenance & Validation Controls (Preserving `P3-DEC-07` & `P3-DEC-03`):**

| Audit Field | Primary Authenticity Authority | Mechanism & Enforcement Plan |
|---|---|---|
| **Critical Lifecycle Events (`CRM_QUOTATION_ACTIVATED`, `CRM_QUOTATION_DEACTIVATED`, `CRM_PROFORMA_INVOICE_DEACTIVATED`, `CRM_ORPHANED_PI_RECONCILED_DEACTIVATED`)** | **PostgreSQL DB (`SECURITY DEFINER` + Trigger Guard)** | Generated exclusively inside `fn_activate_quotation` / `fn_deactivate_quotation` / `fn_reconcile_deactivate_pi`. In two-role environments (where `revy_app_user` exists and differs from function owner), `BEFORE INSERT` provenance trigger rejects (`42501`) any `INSERT` with those critical `action` values when `current_user = 'revy_app_user'` (direct app inserts blocked). |
| **Actor Identity (`actor_user_id`, `performed_by_*`, `role_used`)** | **FastAPI Auth Layer (JWT / Server Session)** | Derived strictly from verified server `CurrentUser` (`get_current_user` / `request.state.current_user`), **never** accepted from HTTP payloads. *(Known residual limit: DB role `revy_app_user` is service-wide and cannot distinguish individual end users if app-server SQL access itself is compromised.)* |
| **Application Identity (`application`)** | **FastAPI Service (`AuditService` Waves 2–4) + DB `BEFORE INSERT` Normalization Check** | Waves 2–4 services pass canonical `application = 'CRM'` explicitly; keep DB constraint safe (`NOT NULL`), tightening allowed `application` enum only after Waves 2–4 fix legacy callers (`default='BREAKFAST'`). |
| **Action Name & Target (`action`, `entity_type`, `target_record_id`)** | **FastAPI Service Allowlist + Server Lookup** | Wave 2–4 emitters pass canonical `recordId` and `entity_type`; `CRM_QUOTATION_ACTIVATED` / `CRM_QUOTATION_DEACTIVATED` provenance verified atomically inside `fn_activate_quotation` / `fn_deactivate_quotation` against locked quotation/PI IDs. |
| **Visibility & RBAC (`P3-DEC-07`)** | **FastAPI `require_crm_audit_viewer`** | Strictly `CRM_ADMIN` only on `GET /crm/audit-logs` & `/export` (no Global Admin `*` bypass without explicit `CRM_ADMIN` membership; preserved unchanged). |

---

## 2. FastAPI Startup & Alembic Separation Architecture

### 2.1 Current Coupling Confirmed in Code
- [backend/start.sh:5](file:///c:/Users/kavav/OneDrive/Desktop/REVY/Revy_Portal/backend/start.sh#L5) and [backend/Dockerfile:41](file:///c:/Users/kavav/OneDrive/Desktop/REVY/Revy_Portal/backend/Dockerfile#L41) execute `alembic upgrade head` inside the application container boot using the runtime `DATABASE_URL`.
- [backend/app/main.py:39](file:///c:/Users/kavav/OneDrive/Desktop/REVY/Revy_Portal/backend/app/main.py#L39) calls `init_db()` → [database.py:60](file:///c:/Users/kavav/OneDrive/Desktop/REVY/Revy_Portal/backend/app/core/database.py#L60) (`Base.metadata.create_all(bind=engine)`), and [init_modules.py:21](file:///c:/Users/kavav/OneDrive/Desktop/REVY/Revy_Portal/backend/app/core/init_modules.py#L21) calls `Base.metadata.create_all(bind=engine)` a second time on every startup.
- [backend/migrations/env.py:23-83](file:///c:/Users/kavav/OneDrive/Desktop/REVY/Revy_Portal/backend/migrations/env.py#L23-L83) reads `DATABASE_URL` by default (referencing stale `ep-silent-sound-b49uucbd*`) and has no `version_table_schema` isolation.

### 2.2 Target Three-Layer Separation

| Track | Credentials & Privileges | Exact Responsibilities | Failure & Safety Semantics |
|---|---|---|---|
| **A. Migration / Release Job** (`revy_migration_owner`) | `MIGRATION_DATABASE_URL` (or CI `-x sqlalchemy.url=...`) connecting as `revy_migration_owner` | Runs `alembic upgrade head` strictly before app deployment; creates tables, indexes, constraints, `SECURITY DEFINER` functions, triggers, and grants to `revy_app_user` | Runs fail-closed host/DB validation (`FAIL-CLOSED-01`); transactional rollback on failure; never embedded in runtime app container credentials |
| **B. FastAPI Runtime Boot** (`revy_app_user`) | Runtime `DATABASE_URL` authenticating as `revy_app_user` (`USAGE` on `public`, `SELECT` on `alembic_version`, `0` DDL) | Runs read-only `verify_alembic_schema()` at `lifespan` start (`SELECT version_num FROM alembic_version`), confirming head matches app minimum required revision (`e4f5a6b7c8d9` once Wave 1+ code deploys) | Raises explicit `RuntimeError("Schema migration required...")` & aborts startup cleanly if `alembic_version` is missing or behind; **zero** `create_all()` and **zero** automatic `alembic upgrade` |
| **C. Idempotent Initialization (`ensure_roles_and_permissions`, `ensure_modules_and_memberships`)** | Same `revy_app_user` runtime session | Executes pure DML (`SELECT`/`INSERT`/`UPDATE`/`DELETE` association sync) on `permissions`, `roles`, `modules`, `module_roles`, `user_module_memberships`, `users` (`crm.admin`), `bms_beverages` | Preserves 100% existing module/membership initialization after removing `init_modules.py:21` `create_all`; SQLite unit tests remain cleanly isolated via `conftest.py` |

### 2.3 Wave 1 Ephemeral Testing Prerequisites vs. Later Deployment Hardening
- **Prerequisite FOR Safe Wave 1 Isolated Testing (DB/Test Infra Only, Zero App Prod Changes):** Update/implement fail-closed target validation + dialect-safe PG engine (`NullPool`, no `check_same_thread`) + schema isolation (`version_table_schema=schema_name`, `SET search_path TO "{schema_name}"`) in test/migration harness (`FAIL-CLOSED-01`, `ISOL-01`). Application `main.py`/`init_modules.py`/`start.sh` refactoring is **NOT** needed for isolated `test_p3_<hex_run_id>` DDL verification.
- **Required BEFORE Non-Test Shared / Production Deployment (`Waves 2–6` Hardening):** Remove `create_all()` from `main.py` & `init_modules.py:21`, add `verify_alembic_schema()`, split `alembic upgrade head` out of `Dockerfile`/`start.sh` into release job using `revy_migration_owner`, and switch app runtime `DATABASE_URL` to `revy_app_user`.

---

## 3. Audit Migration Eligibility Calculation (`1,325` Existing `audit_logs` Rows)

Strictly preserving `P3-DEC-03` Option A (no action-only inference; no reconnection performed):

| Category | Exact Rows in `audit_logs` | Canonical Target Proof Status | Would Become `'CRM'` | Remains `'BREAKFAST'` |
|---|---|---|---|---|
| **Confirmed `0` Match on Empty Tables (`P3-T00-PRE` Observed)** | `81` (`CRM_ACCOUNT_CREATED`) + `27` (`CRM_COMMUNICATION_LOGGED`) = **`108`** | `accounts` = `0` rows & `lead_communications` = `0` rows confirmed in `P3-T00-PRE` | **`0`** confirmed | **`108`** confirmed |
| **Unobserved Tables — Inferred `0` IF User Prompt Summary Holds *(Pending Query)*** | `93` (`CRM_CONTACT_CREATED`) + `156` (`CRM_LEAD_*`: `142+1+12+1`) = **`249`** | `contacts` & `leads` were **not** directly queried in `P3-T00-PRE`; if `0` rows as stated by prompt, `EXISTS` fails for all `249`; **not claimed verified without read-only query** | **Pending (`0..249`)** | **Pending (`0..249`)** |
| **`CRM_USER_*` With Non-Null `target_record_id` *(Unverified Live `users` Match)*** | `13` (`GRANTED`) + `12` (`REVOKED`) + `6` (`ROLE_CHANGED`) = **`31`** | Depends on `EXISTS (SELECT 1 FROM users u WHERE u.id = audit_logs.target_record_id)` (unverified in `P3-T00-PRE`) | **Pending (`0..31`)** | **Pending (`0..31`)** |
| **Guaranteed Excluded `NULL`-ID CRM Rows** | `3` (`GRANTED`) + `3` (`REVOKED`) + `2` (`ROLE_CHANGED`) + `1` (`CRM_NURTURING_ACTIVITY_COMPLETED`) = **`9`** | `target_record_id IS NULL` & `entity_type IS NULL` | **`0`** guaranteed | **`9`** guaranteed |
| **Zero-Count Eligible Actions (`audit_logs = 0`)** | `CRM_ACCOUNT_UPDATED`, `CRM_CONTACT_UPDATED`, `CRM_LEAD_DISQUALIFIED`, `CRM_OPPORTUNITY_CREATED`, `CRM_PROFORMA_INVOICE_EDITED` + remaining `59` Group B actions = **`0`** | Zero rows in `audit_logs` | **`0`** | **`0`** |
| **Non-CRM Rows** | **`928`** (`1,325 - 397`) | Outside `verified_crm_audit_map` | **`0`** | **`928`** guaranteed |
| **TOTAL** | **`1,325`** (`397` CRM + `928` non-CRM) | `1,045` guaranteed unchanged + `280` pending direct `EXISTS` verification | **`0` verified (`0..280` pending `EXISTS`)** | **`1,045` verified minimum** |

---

## 4. Neon Target Identity & Backup / Recovery Checklist

Owner must verify and sign off all 7 items prior to any shared `public` or Wave 1 non-ephemeral run:
1. [ ] **Neon Project ID** explicitly confirmed from Neon Console (resolving ambiguity between `.gsd/STATE.md` and `env.py`).
2. [ ] **Neon Branch ID & Branch Name** confirmed for endpoint host `ep-bold-mud-b5210bnt[-pooler].c-7.us-east-2.aws.neon.tech` / database `neondb`.
3. [ ] **Non-Production Classification** signed off by project owner (never inferred solely from hostname).
4. [ ] **Authoritative Staging & Production Hosts** documented so `env.py` `KNOWN_PRODUCTION_HOST_PATTERNS` blocks real prod/staging hosts unconditionally.
5. [ ] **Neon Snapshot / PITR Availability** confirmed active (retention window & restore capability checked in Neon Console; not assumed).
6. [ ] **Full Logical Backup Verification:** Full `pg_dump --format=custom --schema=public` captured & tested restorable (confirming all 71 tables including `audit_logs`, quotations, PIs — **never** relying on incomplete 22-table [backup_database.py](file:///c:/Users/kavav/OneDrive/Desktop/REVY/Revy_Portal/backend/backup_database.py)).
7. [ ] **Shared-Schema Migration Recovery Procedure Documented:** Exact PITR timestamp `T0` / Neon branch restore steps documented + dry-run validated prior to touching shared `public`.

---

## 5. Dependency-Ordered Migration Execution Sequence (`P3-T01` → `P3-T04`)

Sequential order (each task requires previous migration completion in target schema): **`a4b5c6d7e8f9` → `P3-T01` (`b1c2d3e4f5a6`) → `P3-T02` (`c2d3e4f5a6b7`) → `P3-T03` (`d3e4f5a6b7c8`) → `P3-T04` (`e4f5a6b7c8d9`)**.

| Stage | Activities Included | Authorization Gate Required |
|---|---|---|
| **Stage 1: Static Review** *(Complete)* | Phase 2/3 spec reconciliation, 75-pair [PHASE3_AUDIT_SOURCE_EVIDENCE.md](file:///c:/Users/kavav/OneDrive/Desktop/REVY/Revy_Portal/docs/phase3/PHASE3_AUDIT_SOURCE_EVIDENCE.md), `lead_communications` fix, role/startup review | Authorized & complete; `P3-T00-PRE` complete |
| **Stage 2: Offline Safety Validation (`FAIL-CLOSED-01`)** | Harden `env.py` + test PG helper host/DB allowlists & test all 10 sentinel cases (`0` DB connections) + optional read-only `contacts`/`leads`/`users` `EXISTS` follow-up | Requires **explicit authorization to edit test/guard files (`env.py`/PG test helper)** (and read-only DB auth if querying `contacts`/`leads`/`users`) |
| **Stage 3: Ephemeral Isolated-Schema Wave 1 Test (`test_p3_<hex_run_id>`)** | Author Migrations 1–4 (`b1c2d3e4f5a6`–`e4f5a6b7c8d9`); run `a4b5c6d7e8f9` → `e4f5a6b7c8d9` inside OID/owner-verified `test_p3_<hex_run_id>` (zero `public.` DDL; dynamic `current_schema()` in `SECURITY DEFINER`); run `ISOL-01`, `MIG-01..04`, `DB-IMM-PI`, `DB-IMM-Q` (both `revy_app_user` negative spoof checks & owner residual log), `COMPAT-01`, ephemeral `downgrade`, OID-checked `DROP SCHEMA ... CASCADE` | Requires **explicit Wave 1 Authorization** (`P3-T01`–`P3-T05-GATE` in isolated schema only) |
| **Stage 4: Shared Non-Production `public` Migration** | Complete Section 4 Neon Owner Checklist + PITR `T0` + `pg_dump`; provision `revy_migration_owner` & `revy_app_user`; run coordinated startup/app hardening (`Waves 2–6` `create_all` removal + API refactor) alongside `alembic upgrade e4f5a6b7c8d9` | Requires **separate explicit Shared-Schema Authorization + Waves 2–6 App Authorization** |
| **Stage 5: Production Deployment** | Verified anonymized-clone rehearsal, PITR `T0` confirmed, coordinated maintenance window, `ALLOW_PRODUCTION_MIGRATIONS='true'` release job (`revy_migration_owner`) + `revy_app_user` runtime | Requires **separate explicit Production Release Authorization** (out of Phase 3 scope) |

---

## 6. Readiness Decision Across All Four Execution Tiers (`Wave 1 ON HOLD`)

| Readiness Tier | Status | Exact Gate & Conditions |
|---|---|---|
| **1. Static Architecture Acceptance** | **ACCEPTED / READY** | Security-corrected 71-table role matrix (`departments` tightened, `roles` legacy delete noted), Quotation `Draft`-only `INSERT` trigger/constraints, concrete dynamic `SET search_path` `SECURITY DEFINER` design, `audit_logs` authenticity vs append-only boundaries, and startup separation documented cleanly. |
| **2. Isolated-Schema Implementation (`test_p3_<hex_run_id>`)** | **READY PENDING EXPLICIT WAVE 1 AUTHORIZATION** | `P3-T00-PRE` **COMPLETE**. Ready to author `b1c2d3e4f5a6`–`e4f5a6b7c8d9` and run `FAIL-CLOSED-01`, `ISOL-01`, `MIG-01..04`, `DB-IMM-PI`, `DB-IMM-Q` (incl. `INS-01..06` & `SP-01..04`), and `COMPAT-01` inside `test_p3_<hex_run_id>` **once authorized** (subject to reviewer sign-off on `PHASE3_AUDIT_SOURCE_EVIDENCE.md` for `P3-T02`). |
| **3. Shared-Schema Non-Prod Migration (`public`)** | **BLOCKED / NOT READY** | Blocked on: (1) Neon owner target & empty-CRM confirmation checklist, (2) full 71-table `pg_dump` + verified Neon PITR `T0`, (3) provisioning `revy_migration_owner` & `revy_app_user` (resolving `neondb_owner` bypass), (4) Waves 2–6 startup `create_all()` removal, `start.sh`/`Dockerfile` migration split, legacy PI/Quotation endpoint refactoring & `RT-ROLE-01..07` verification, and (5) explicit shared-schema execution authorization. |
| **4. Production Readiness** | **BLOCKED / OUT OF PHASE 3 SCOPE** | Blocked pending shared-schema soak verification, anonymized clone dry-run, restorable PITR `T0` confirmation, coordinated Waves 2–6 deployment, and separate explicit Production Release Authorization. |

### 6.1 Explicit Per-Task Status

| Task / Workstream | Decision | Reason / Condition |
|---|---|---|
| **`P3-T00-PRE`** | **COMPLETE** | Verified `neondb`, PG `18.7`, `a4b5c6d7e8f9`, `neondb_owner`, `1,325` audit rows, and `0`-row CRM subsets |
| **`P3-T01` (`b1c2d3e4f5a6`)** | **READY FOR ISOLATED WAVE 1 AUTHORIZATION** | Schema spec reconciled (`DEFAULT 'NOT_REVIEWED'`), self-parent precheck defined, additive compatibility clear |
| **`P3-T02` (`c2d3e4f5a6b7`)** | **CONDITIONALLY READY / HELD PENDING EVIDENCE SIGN-OFF** | `lead_communications` reconciled & 75-pair evidence complete; requires reviewer sign-off on `15` `DB_FK_PROVEN` + `60` `UNVERIFIED` historical rows (and optional `contacts`/`leads`/`users` read-only `EXISTS` query) |
| **`P3-T03` (`d3e4f5a6b7c8`)** | **READY FOR ISOLATED TESTING (DOWNSTREAM OF `P3-T01`, `P3-T02`)** | Draft `DEFAULT false`/`'Draft'` + clean-state `CHECK` constraints specified; blocked strictly behind `P3-T01` & `P3-T02` execution order |
| **`P3-T04` (`e4f5a6b7c8d9`)** | **READY FOR ISOLATED TESTING; BLOCKED FOR ENFORCEABLE/SHARED ROLLOUT** | Includes `trg_quotation_insert_guard`, dynamic `{q_schema}` `SECURITY DEFINER` `SET search_path`, `audit_logs` critical-action `BEFORE INSERT` provenance check, and `ON DELETE RESTRICT`; enforceable/shared deployment blocked on `revy_migration_owner` / `revy_app_user` provisioning & Waves 2–6 hardening |
| **`P3-T05-GATE` (`FAIL-CLOSED-01` / `COMPAT-01`)** | **READY TO AUTHOR TEST HARNESS UPON APPROVAL** | `env.py` stale host + `database.py:18` `check_same_thread` must be fixed before running PG tests |
