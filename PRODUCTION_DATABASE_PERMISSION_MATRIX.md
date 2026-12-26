# REVY Portal – Production Database Permission Matrix (`revy_app_user`)

**Owner Role (Migrations Only):** `revy_migration_owner`  
**Runtime Application Role (`DATABASE_URL`):** `revy_app_user` (least-privilege, `REVOKE CREATE ON SCHEMA ... FROM revy_app_user, PUBLIC`, `GRANT USAGE ON SCHEMA ...`)

## 1. Table Privilege Matrix (77 ORM Tables + `alembic_version`)

| Privilege Level | Tables | Source Migration |
|---|---|---|
| **SELECT only** (6) | `alembic_version`, `departments`, `files`, `crm_proforma_invoices`, `crm_proforma_invoice_revisions`, `crm_proforma_invoice_items` | `e4f5a6b7c8d9` |
| **SELECT, INSERT** (5) | `audit_logs`, `crm_opportunity_stage_history`, `crm_service_price_history`, `crm_package_components`, `crm_package_addon_configurations` | `e4f5a6b7c8d9` |
| **SELECT, INSERT + Column-Restricted UPDATE** (1) | `crm_opportunity_quotations` (UPDATE restricted to 16 Draft metadata/content columns; lifecycle columns `status`, `is_active`, `activated_*`, `deactivated_*` blocked from direct UPDATE) | `e4f5a6b7c8d9` |
| **SELECT, INSERT, UPDATE** (44) | `users`, `roles`, `permissions`, `modules`, `module_roles`, `employees`, `notifications`, `breakfast_settings`, `breakfast_reasons`, `breakfast_non_participation_periods`, `breakfast_daily_entries`, `breakfast_temporary_requests`, `breakfast_fund_requests`, `breakfast_money_transactions`, `bms_beverages`, `bms_beverage_entries`, `accounts`, `contacts`, `leads`, `lead_communications`, `crm_lead_nurturing`, `crm_nurturing_activities`, `crm_opportunities`, `crm_consulting_engagements`, `crm_sample_submissions`, `crm_sample_tests`, `crm_testing_charges`, `crm_product_transactions`, `crm_idempotency_records`, `crm_sequences`, `crm_service_categories`, `crm_billing_units`, `crm_reporting_units`, `crm_sample_types`, `crm_testing_methods`, `crm_currencies`, `crm_tax_configurations`, `crm_services`, `crm_packages`, `crm_package_versions`, `crm_company_settings` + **`crm_price_lists`, `crm_quotations`** | `e4f5a6b7c8d9`, `f5a6b7c8d9e0`, `e6f7a8b9c0d1` |
| **SELECT, INSERT, DELETE** (4) | `role_permissions`, `user_roles`, `module_role_permissions` + **`crm_opportunity_additional_contacts`** | `e4f5a6b7c8d9`, `e6f7a8b9c0d1` |
| **SELECT, INSERT, UPDATE, DELETE** (18) | `user_module_memberships`, `breakfast_records`, `breakfast_additional_orders`, `breakfast_orders`, `breakfast_order_items`, `public_holidays`, `lead_requirement_types`, `lead_contact_methods`, `lead_additional_contacts`, `crm_milestones`, `crm_tax_rates`, `crm_service_sample_types`, `crm_service_testing_methods`, `crm_service_reporting_parameters`, `crm_opportunity_quotation_items` + **`crm_price_list_items`, `crm_quotation_items`, `crm_opportunity_items`** | `e4f5a6b7c8d9`, `e6f7a8b9c0d1` |

## 2. `SECURITY DEFINER` Functions & Triggers

- **Owned by `revy_migration_owner` (`REVOKE ALL ... FROM PUBLIC`, `GRANT EXECUTE ... TO revy_app_user`):**
  - `fn_activate_quotation(...)` — `SET search_path = pg_catalog, <validated_schema>`
  - `fn_deactivate_quotation(...)` — `SET search_path = pg_catalog, <validated_schema>`
  - `fn_reconcile_deactivate_pi(...)` — `SET search_path = pg_catalog, <validated_schema>`
- **Trigger Functions (`REVOKE ALL ... FROM PUBLIC`):**
  - `prevent_audit_log_mutation()` (`trg_audit_logs_append_only`)
  - `fn_trg_audit_logs_provenance()` (`trg_audit_logs_provenance`)
  - `fn_trg_quotation_insert_guard()`, `fn_trg_quotation_immutable()`, `fn_trg_quotation_item_immutable()`, `fn_trg_quotation_transition_integrity()`
  - `fn_trg_pi_master_immutable()`, `fn_trg_pi_revision_immutable()`, `fn_trg_pi_item_immutable()`

## 3. Validation Status

- **Static / ORM Matrix Completeness:** **Verified** (`test_all_orm_tables_covered_by_revy_app_user_permission_matrix` — 0 missing tables; `e6f7a8b9c0d1` also enforces `REVOKE CREATE ON SCHEMA ... FROM "revy_app_user", PUBLIC`, `GRANT USAGE ON SCHEMA ...`, and fails with `RAISE EXCEPTION` if any of the 6 Branch A tables is missing on PostgreSQL).
- **Schema `CREATE` Revocation Impact:** `REVOKE CREATE ON SCHEMA ... FROM "revy_app_user", PUBLIC` matches PostgreSQL 15+ default hardening; `revy_migration_owner` (schema/object owner) retains `CREATE`, while any non-owner custom deployment role relying on `PUBLIC` `CREATE` would require an explicit grant.
- **Schema Isolation Guard:** **Verified** (`test_merge_migration_schema_isolation_guard` confirms `public` and `test_p3_<12hex>` are accepted and unexpected schemas are rejected).
- **Live PostgreSQL Role Enforcement:** **Pending / Blocked Locally** (`TEST_DATABASE_URL` and `STAGING_DATABASE_URL` are `<missing>`, and no local PG server binaries or running Docker daemon are available; `RUN_PG_INTEGRATION_TESTS=1` must run in staging/CI PostgreSQL before production).
