# REVY Portal – Production Data Preservation Matrix

## 1. Module-Wise Data Preservation Summary

| Module | Preserved Tables | Data Operations in Pending Migrations | Cross-Module Risk | Validation Result |
|---|---|---|---|---|
| **Breakfast & BMS** | `breakfast_records`, `breakfast_daily_entries`, `breakfast_additional_orders`, `breakfast_orders`, `breakfast_order_items`, `breakfast_money_transactions`, `breakfast_fund_requests`, `breakfast_settings`, `breakfast_reasons`, `breakfast_non_participation_periods`, `public_holidays`, `bms_beverages`, `bms_beverage_entries`, `breakfast_temporary_requests` | `f5a6b7c8d9e0` creates `breakfast_temporary_requests` if missing and grants `SELECT, INSERT, UPDATE` to `revy_app_user`. Zero `UPDATE`/`DELETE` on existing Breakfast/BMS data. | **Low** — `c2d3e4f5a6b7` filters `audit_logs` only for 75 `CRM_*` actions. | **Verified** in SQLite (`test_production_migration_readiness.py`). |
| **Auth, Users, Roles & Employees** | `users`, `roles`, `permissions`, `role_permissions`, `user_roles`, `modules`, `module_roles`, `module_role_permissions`, `user_module_memberships`, `employees`, `departments` | No data modifications. `e4f5a6b7c8d9` re-grants explicit `revy_app_user` DML permissions. | **Low** — `departments` & `files` remain `SELECT`-only for `revy_app_user`. | **Verified** by `test_all_orm_tables_covered_by_revy_app_user_permission_matrix`. |
| **Audit Logs (Shared)** | `audit_logs` | `c2d3e4f5a6b7` adds 4 nullable columns (`actor_user_id`, `entity_type`, `version_reference`, `reason`), backfills `application='CRM'` strictly on 75 verified `(action, entity_type)` `CRM_*` pairs, and installs `trg_audit_logs_append_only` (`BEFORE UPDATE OR DELETE`). `e4f5a6b7c8d9` adds `trg_audit_logs_provenance` (`BEFORE INSERT`). | **Medium** — Global append-only trigger blocks any future `UPDATE`/`DELETE` on `audit_logs` across all modules. | **Verified** in SQLite that `BREAKFAST` audit logs remain `'BREAKFAST'`. PG trigger execution **Pending** live PG test. |
| **CRM – Accounts (Shared)** | `accounts` | `b1c2d3e4f5a6` adds 19 structured address/reconciliation columns, preserves legacy `address`, `billing_address`, `shipping_address` untouched, sets `NOT_REVIEWED` / `PARTIALLY_RECONCILED`, and aborts if self-parent or cycles exist. | **Low** — Legacy address columns preserved 100%. | **Verified** in SQLite (`test_production_migration_readiness.py`). |
| **CRM – Currencies & Opportunities** | `crm_currencies`, `crm_opportunities` | `d5e6f7a8b9c0` adds `exchange_rate` (`1.0` default), adds `currency_id` FK, maps existing codes without duplicates, normalizes `Wastewater Treatment (WWT)` -> `WWT`. | **Low** — Existing non-WWT valid values (`Biogas`, `WWT`) untouched. | **Verified** in SQLite (`test_production_migration_readiness.py`). |
| **CRM – Quotations, PI & Opp Items** | `crm_opportunity_quotations`, `crm_opportunity_quotation_items`, `crm_proforma_invoices`, `crm_proforma_invoice_revisions`, `crm_proforma_invoice_items`, `crm_price_lists`, `crm_price_list_items`, `crm_quotations`, `crm_quotation_items`, `crm_opportunity_items` | `d3e4f5a6b7c8` & `e4f5a6b7c8d9` normalize statuses/origin/snapshots and install immutability triggers + `SECURITY DEFINER` procedures. Branch A creates independent `crm_quotations` and `crm_opportunity_items`. | **None** — Opportunity Items and Quotation Items remain 100% independent. | **Verified** in SQLite. PG triggers **Pending** live PG test. |

## 2. Migration-by-Migration Reversibility

| Revision | Tables/Columns Affected | Reversibility |
|---|---|---|
| `a2b3c4d5e6f7` | Creates `crm_price_lists`, `crm_price_list_items`, `crm_quotations`, `crm_quotation_items` | Reversible (drops new tables; data in those tables lost on downgrade) |
| `b3c4d5e6f7a8` | Creates `crm_opportunity_items` | Reversible (drops new table) |
| `c4d5e6f7a8b9` | Alters `crm_opportunity_items.quantity` (`Numeric` -> `Integer >= 1`) | Reversible schema; rounding cannot un-round fractional quantities |
| `d5e6f7a8b9c0` | Adds `exchange_rate`, `currency_id`, `crm_opportunity_additional_contacts`; normalizes `business_area` | Schema reversible; `business_area` normalization and auto-inserted currency rows are not reverted |
| `b1c2d3e4f5a6` | Adds 19 columns + check constraints on `accounts` | Schema reversible (drops new columns; legacy columns preserved) |
| `c2d3e4f5a6b7` | Adds 4 columns on `audit_logs`, backfills `CRM`, installs `trg_audit_logs_append_only` | Trigger & columns reversible; `application='CRM'` backfill not reverted |
| `d3e4f5a6b7c8` | Adds 12 cols on `crm_opportunity_quotations`, 2 cols on items, `Numeric(18,4)` qty | Schema reversible; status/active normalization not reverted |
| `e4f5a6b7c8d9` | Adds 5 cols on `crm_proforma_invoices`, 6 cols on revisions, triggers, `SECURITY DEFINER` fns, 71-table grants | Triggers/columns reversible; `REVOKE ALL` / `GRANT` changes require backup or explicit re-grant |
| `f5a6b7c8d9e0` | Creates `breakfast_temporary_requests` | Reversible (drops table if downgraded) |
| `e6f7a8b9c0d1` | Merge revision + `revy_app_user` grants on 6 new Branch A tables | Reversible (pass-through) |
