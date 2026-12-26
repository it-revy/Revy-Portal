# REVY Portal – Database Migration Fix Report

## 1. Migration Dependency Chain Verification

Verified using `python -m alembic history --verbose` and `python -m alembic heads`:

- **Single Head:** `c0d1e2f3a4b5 (head)`
- **Chain from live production revision (`a8b9c0d1e2f3`) to expected head (`c0d1e2f3a4b5`):**

```text
e6f7a8b9c0d1 (mergepoint: d5e6f7a8b9c0, f5a6b7c8d9e0)
  └── f7a8b9c0d1e2 (move client_status to opp and lead currency_id)
        └── a8b9c0d1e2f3 (add lead contact and company columns)  <-- LIVE DB REVISION
              └── b9c0d1e2f3a4 (add currency_id and currency to accounts)
                    └── c0d1e2f3a4b5 (time-based price lists and opp pricing)  <-- EXPECTED HEAD
```

No duplicate revision IDs, missing files, or multiple heads exist.

## 2. Pending & Intermediate Migration Inspection

### `b9c0d1e2f3a4_add_currency_to_accounts.py`
- Adds nullable `currency_id` (`String(36)`, FK `crm_currencies.id ON DELETE RESTRICT`) and index `ix_accounts_currency_id` to `accounts`.
- Adds nullable `currency` (`String(10)`) to `accounts`.
- Guards every operation with table/column/index existence checks (`inspector`).
- Safe for existing `accounts` rows (all new columns nullable).

### `c0d1e2f3a4b5_time_based_price_lists_and_opp_pricing.py`
- `crm_price_lists`: adds nullable `price_list_id` (`String(50)`, unique index `ix_crm_price_lists_price_list_id`), nullable `start_date` (`Date`, indexed), nullable `end_date` (`Date`, indexed), and nullable `currency_id` (`String(36)`, FK `crm_currencies.id ON DELETE RESTRICT`, indexed). Unique index allows multiple `NULL` values in PostgreSQL, so existing rows will not conflict.
- `crm_price_list_items`: adds nullable `description` (`Text`).
- `crm_opportunities`: adds nullable `price_list_id` (`String(36)`, FK `crm_price_lists.id ON DELETE SET NULL`, indexed).
- `crm_opportunity_items`: adds non-nullable `unit_price` (`Numeric(18, 4)`, `server_default='0.0'`), `total_price` (`Numeric(18, 2)`, `server_default='0.0'`), and `currency` (`String(10)`, `server_default='INR'`). Server defaults safely backfill existing rows without data loss.

## 3. Files Modified

1. `backend/migrate.sh`
   - Switched to POSIX `#!/bin/sh` with `set -eu` and resolved script directory (`cd "$SCRIPT_DIR"`).
   - Added upfront validation that `ALLOW_PRODUCTION_MIGRATIONS=true` is set when `ENVIRONMENT=production|prod`.
   - Added pre-upgrade single-head verification (`ScriptDirectory.get_heads()`).
   - Added post-upgrade verification (`python -m alembic current`) confirming the database reached the expected head (`c0d1e2f3a4b5`), exiting non-zero on any mismatch or failure.
   - Never prints `MIGRATION_DATABASE_URL` or any credentials.

2. `backend/tests/test_production_migration_readiness.py`
   - Updated `test_alembic_single_merge_head_and_graph_integrity` to assert the current single head `c0d1e2f3a4b5` and full ancestor chain (`a8b9c0d1e2f3`, `b9c0d1e2f3a4`, `c0d1e2f3a4b5`).

3. `backend/tests/test_alembic_schema_verification.py`
   - Added `test_10_upgrade_from_a8b9c0d1e2f3_to_c0d1e2f3a4b5_preserves_data_and_is_idempotent` verifying:
     - `verify_alembic_schema()` rejects `a8b9c0d1e2f3` with `missing head(s): ['c0d1e2f3a4b5']`.
     - Upgrading `a8b9c0d1e2f3 -> b9c0d1e2f3a4 -> c0d1e2f3a4b5` succeeds and preserves existing `accounts`, `crm_price_lists`, `crm_opportunities`, and `crm_opportunity_items` records.
     - Re-running `alembic upgrade head` is idempotent.
     - `verify_alembic_schema()` passes at `c0d1e2f3a4b5`.

## 4. Local Validation & Test Results

- `python -m compileall app -q`: **Passed** (exit code 0).
- `python -m alembic heads`: **Passed** (`c0d1e2f3a4b5 (head)`).
- `pytest tests/test_alembic_schema_verification.py tests/test_pg_fail_closed_and_isolation.py tests/test_crm_price_list_currency_and_lead_regression.py tests/test_production_migration_readiness.py -v`:
  - **47 passed, 1 skipped** (`TestAuthorizedPostgresIsolationIntegration::test_isolated_schema_alembic_lifecycle_and_cleanup` skipped because live PostgreSQL integration env vars `RUN_PG_INTEGRATION_TESTS=1` and a reachable PostgreSQL instance are not available in this local sandbox).
