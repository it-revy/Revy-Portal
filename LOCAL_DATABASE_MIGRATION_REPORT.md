# Local Database Migration Report – REVY Portal

**Date:** 2026-12-26  
**Target Database:** Supabase PostgreSQL (`postgresql://aws-0-ap-northeast-1.pooler.supabase.com/postgres`)  
**Target Schema:** `public`

## 1. Revision Summary

- **Previous Database Revision:** `a8b9c0d1e2f3`
- **Migration Sequence Executed:**
  - `a8b9c0d1e2f3` → `b9c0d1e2f3a4` (*Add currency_id and currency columns to accounts table*)
  - `b9c0d1e2f3a4` → `c0d1e2f3a4b5` (*Time-based Price Lists, Opportunity price_list_id, and OpportunityItem pricing*)
- **Final Database Revision:** `c0d1e2f3a4b5 (head)`

## 2. Pre-Flight & Permissions Verification

- **Database Connectivity:** `SELECT 1` returned `1`
- **Active Database / Schema:** `postgres` / `public`
- **Database Role:** `postgres` (via `postgres.vdwswboppiuqeffpudvk`)
- **Schema Privileges on `public`:** `USAGE = True`, `CREATE = True`
- **Table Ownership:** `accounts`, `crm_price_lists`, `crm_price_list_items`, `crm_opportunities`, `crm_opportunity_items`, and `alembic_version` are all owned by `postgres`.
- **Single Alembic Head Verified:** `c0d1e2f3a4b5`

## 3. Backup Verification

- **JSON Backup:** [backend/data_backups/database_pre_migration_backup_20261226_051428.json](file:///c:/Users/kavav/OneDrive/Desktop/REVY/Revy_Portal/backend/data_backups/database_pre_migration_backup_20261226_051428.json) (`660,426` bytes, valid JSON containing `users: 11`, `employees: 10`, `departments: 9`, `breakfast_records: 255`, `breakfast_daily_entries: 54`, `breakfast_additional_orders: 17`, `breakfast_money_transactions: 78`, etc.).
- **PostgreSQL Dump Backup:** [backend/data_backups/pg_backup_20261226_053004.dump](file:///c:/Users/kavav/OneDrive/Desktop/REVY/Revy_Portal/backend/data_backups/pg_backup_20261226_053004.dump) (`788,558` bytes).

## 4. Migration Execution Output

Executed via [backend/scripts/run_migration.ps1](file:///c:/Users/kavav/OneDrive/Desktop/REVY/Revy_Portal/backend/scripts/run_migration.ps1) (DryRun passed first, then live execution via Git Bash `backend/migrate.sh`):

```text
=== Running dedicated Alembic release migrations (target_schema=public, expected_head=c0d1e2f3a4b5) ===
INFO  [alembic.runtime.migration] Context impl PostgresqlImpl.
INFO  [alembic.runtime.migration] Will assume transactional DDL.
INFO  [alembic.runtime.migration] Running upgrade a8b9c0d1e2f3 -> b9c0d1e2f3a4, Add currency_id and currency columns to accounts table
INFO  [alembic.runtime.migration] Running upgrade b9c0d1e2f3a4 -> c0d1e2f3a4b5, Time-based Price Lists, Opportunity price_list_id, and OpportunityItem pricing
INFO  [alembic.runtime.migration] Context impl PostgresqlImpl.
INFO  [alembic.runtime.migration] Will assume transactional DDL.
c0d1e2f3a4b5 (head)
=== Migration verification passed: database is at head c0d1e2f3a4b5 ===
```

> **Note on `run_migration.ps1` Step 7:** `migrate.sh` exited cleanly with `c0d1e2f3a4b5 (head)`, while `run_migration.ps1` Step 7 reported a false-positive mismatch because PowerShell's `-notmatch` operator was applied to an array of output lines (`2>&1`) instead of a joined string. Independent verification with `alembic current --verbose` and `SELECT version_num FROM public.alembic_version` confirmed `c0d1e2f3a4b5`.

## 5. Schema Changes & Record Integrity

### Tables and Columns Added
- **`accounts`**: `currency_id` (`VARCHAR(36) NULL`), `currency` (`VARCHAR(10) NULL`), index `ix_accounts_currency_id`
- **`crm_price_lists`**: `price_list_id` (`VARCHAR(50) NULL`), `start_date` (`DATE NULL`), `end_date` (`DATE NULL`), `currency_id` (`VARCHAR(36) NULL`), indexes `ix_crm_price_lists_price_list_id`, `ix_crm_price_lists_start_date`, `ix_crm_price_lists_end_date`, `ix_crm_price_lists_currency_id`
- **`crm_price_list_items`**: `description` (`TEXT NULL`)
- **`crm_opportunities`**: `price_list_id` (`VARCHAR(36) NULL`), index `ix_crm_opportunities_price_list_id`
- **`crm_opportunity_items`**: `unit_price` (`NUMERIC(18, 4) NOT NULL`), `total_price` (`NUMERIC(18, 2) NOT NULL`), `currency` (`VARCHAR(10) NOT NULL`)

### Record Counts Verified Post-Migration
- `users`: `11`
- `employees`: `10`
- `departments`: `9`
- `breakfast_records`: `255`
- `breakfast_daily_entries`: `54`
- `breakfast_additional_orders`: `17`
- `breakfast_money_transactions`: `78`
- `accounts`, `contacts`, `leads`, `crm_opportunities`, `crm_opportunity_items`, `crm_quotations`, `crm_price_lists`, `crm_price_list_items`: `0`
