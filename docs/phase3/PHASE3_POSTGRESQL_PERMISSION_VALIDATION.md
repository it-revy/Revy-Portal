# Phase 3 — PostgreSQL Least-Privilege Role & Permission Validation

**Verification Classification:** **Verified by real PostgreSQL 18.6** (`test_pg_phase3_full_security_and_lifecycle.py::TestStage5LeastPrivilegeMatrix`).

## 1. Provisioned Roles Verification (`pg_catalog.pg_roles`)

Executed `backend/scripts/provision_db_roles.sql` on disposable local PostgreSQL 18.6 (`neondb`) and verified:

| Role | `rolsuper` | `rolinherit` | `rolcreaterole` | `rolcreatedb` | `rolbypassrls` | `rolcanlogin` | Owned Objects in Test Schema |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| `revy_migration_owner` | `false` | `true` | `false` | `false` | `false` | `true` | **70 / 70 tables**, schema, triggers, 3 `SECURITY DEFINER` functions |
| `revy_app_user` | `false` | `true` | `false` | `false` | `false` | `true` | **0 objects**; `USAGE` only (`CREATE` revoked) |

- Verified `revy_app_user` DDL attempt (`CREATE TABLE rogue_table (id INT)`) fails immediately with `42501` (`permission denied for schema`).
- Verified `PUBLIC` schema `CREATE` privilege is revoked (`has_schema_privilege('public', schema, 'CREATE') == False`).

## 2. Schema Drift Finding: `breakfast_temporary_requests` (70 Live vs 71 Declared Tables)

- Migration `e4f5a6b7c8d9` enumerates **71** tables in its privilege categories based on SQLAlchemy `Base.metadata`.
- Running the complete Alembic migration chain (`47bcd72922b2` through `e4f5a6b7c8d9`) on clean PostgreSQL creates **70 tables**.
- **Missing Table:** `breakfast_temporary_requests` is defined in [model.py](file:///c:/Users/kavav/OneDrive/Desktop/REVY/Revy_Portal/backend/app/breakfast/model.py#L247) (which works on SQLite `create_all()`) but has no `CREATE TABLE` Alembic migration in revisions `47bcd72922b2..e4f5a6b7c8d9`. Because `e4f5a6b7c8d9` guards each `GRANT` loop with `IF EXISTS (... pg_tables ...)`, migration upgrade succeeds cleanly without error while granting across all **70** live migrated tables.

## 3. Complete Live PostgreSQL Table Privilege Probe Matrix (All 70 Live Tables)

Verified via BOTH `pg_catalog.has_table_privilege` AND live `revy_app_user` SQL statements (`SELECT`, `INSERT`, `UPDATE`, `DELETE` inside rolled-back savepoints):

- **Legend:** `ALLOWED` / `ALLOWED_ACL_CHECK_<PGCODE>` = PostgreSQL granted ACL (statement passed ACL and only hit `NOT NULL`/`CHECK` constraint or trigger on dummy probe); `ALLOWED_ACL_TRIGGER_42501` = ACL granted and row trigger (`fn_trg_quotation_item_immutable`) executed; `DENIED_42501` = PostgreSQL ACL rejected operation (`permission denied`).

### Category A — `SELECT` Only (6 Tables)
`alembic_version`, `departments`, `files`, `crm_proforma_invoices`, `crm_proforma_invoice_revisions`, `crm_proforma_invoice_items`
- Verified Results (`6/6`): `SELECT` = `ALLOWED`; `INSERT` = `DENIED_42501`; `UPDATE` = `DENIED_42501`; `DELETE` = `DENIED_42501`.

### Category B — `SELECT`, `INSERT` Only (5 Tables)
`audit_logs`, `crm_opportunity_stage_history`, `crm_service_price_history`, `crm_package_components`, `crm_package_addon_configurations`
- Verified Results (`5/5`): `SELECT` = `ALLOWED`; `INSERT` = `ALLOWED_ACL_CHECK_23502`; `UPDATE` = `DENIED_42501`; `DELETE` = `DENIED_42501`.

### Category C — Column-Restricted `UPDATE` (1 Table)
`crm_opportunity_quotations`
- `SELECT` = `ALLOWED`; `INSERT` = `ALLOWED_ACL_CHECK_23502`; `DELETE` = `DENIED_42501`.
- **Column `UPDATE` Grants (`pg_catalog.has_column_privilege`):**
  - **Allowed (`true`) — 16 editable Draft columns:** `reference_name`, `title`, `selected_address_type`, `kind_attention_title`, `kind_attention_name`, `amount`, `subtotal`, `currency`, `quotation_date`, `valid_until_date`, `terms_and_conditions`, `notes`, `tax_type`, `tax_configuration_id`, `updated_by_id`, `updated_at`.
  - **Denied (`false` + SQL `UPDATE ... SET status='Activated'` rejected with `42501`) — Protected lifecycle/financial/identity columns:** `status`, `is_active`, `activated_at`, `activated_by_id`, `activation_idempotency_key`, `deactivated_at`, `deactivated_by_id`, `deactivation_reason`, `cgst_amount`, `sgst_amount`, `igst_amount`, `total_tax`, `discount_amount`, `address_snapshot`, `quotation_number`, `revision_number`, `opportunity_id`.

### Category D — `SELECT`, `INSERT`, `DELETE` Only (3 Tables)
`role_permissions`, `user_roles`, `module_role_permissions`
- Verified Results (`3/3`): `SELECT` = `ALLOWED`; `INSERT` = `ALLOWED_ACL_CHECK_23502`; `UPDATE` = `DENIED_42501`; `DELETE` = `ALLOWED`.

### Category E — `SELECT`, `INSERT`, `UPDATE` Only (40 Live Migrated Tables + 1 Model-Only Unmigrated Table)
`accounts`, `bms_beverage_entries`, `bms_beverages`, `breakfast_daily_entries`, `breakfast_fund_requests`, `breakfast_money_transactions`, `breakfast_non_participation_periods`, `breakfast_reasons`, `breakfast_settings`, `contacts`, `crm_billing_units`, `crm_company_settings`, `crm_consulting_engagements`, `crm_currencies`, `crm_idempotency_records`, `crm_lead_nurturing`, `crm_nurturing_activities`, `crm_opportunities`, `crm_packages`, `crm_package_versions`, `crm_product_transactions`, `crm_reporting_units`, `crm_sample_submissions`, `crm_sample_tests`, `crm_sample_types`, `crm_sequences`, `crm_service_categories`, `crm_services`, `crm_tax_configurations`, `crm_testing_charges`, `crm_testing_methods`, `employees`, `lead_communications`, `leads`, `module_roles`, `modules`, `notifications`, `permissions`, `roles`, `users` *(plus `breakfast_temporary_requests` unmigrated in Alembic)*
- Verified Results (`40/40` live): `SELECT` = `ALLOWED`; `INSERT` = `ALLOWED_ACL_CHECK_23502`; `UPDATE` = `ALLOWED`; `DELETE` = `DENIED_42501`.

### Category F — Full DML `SELECT`, `INSERT`, `UPDATE`, `DELETE` (15 Tables)
`breakfast_additional_orders`, `breakfast_order_items`, `breakfast_orders`, `breakfast_records`, `crm_milestones`, `crm_opportunity_quotation_items`, `crm_service_reporting_parameters`, `crm_service_sample_types`, `crm_service_testing_methods`, `crm_tax_rates`, `lead_additional_contacts`, `lead_contact_methods`, `lead_requirement_types`, `public_holidays`, `user_module_memberships`
- Verified Results (`14/15`): `SELECT` = `ALLOWED`; `INSERT` = `ALLOWED_ACL_CHECK_23502`; `UPDATE` = `ALLOWED`; `DELETE` = `ALLOWED`.
- Verified Result (`crm_opportunity_quotation_items`): `SELECT` = `ALLOWED`; `DELETE` = `ALLOWED`; `INSERT`/`UPDATE` = `ALLOWED_ACL_TRIGGER_42501` (ACL passed and `fn_trg_quotation_item_immutable` enforced non-Draft immutability).
