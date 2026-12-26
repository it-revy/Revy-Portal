# REVY Portal – Database Recovery and Rollback Procedure

## 1. PostgreSQL Transactional Safety

Alembic runs each migration (`b9c0d1e2f3a4` and `c0d1e2f3a4b5`) inside a PostgreSQL DDL transaction (`with context.begin_transaction():` in `backend/migrations/env.py`).
- If `b9c0d1e2f3a4` or `c0d1e2f3a4b5` fails mid-execution, PostgreSQL automatically rolls back the failed migration's DDL changes and `alembic_version` remains at the last committed revision (`a8b9c0d1e2f3` or `b9c0d1e2f3a4`).
- `backend/migrate.sh` uses `set -eu` and exits non-zero immediately on failure, preventing Render from starting the new application container against a partially migrated schema.

## 2. Diagnostic Inspection (Read-Only)

If a migration fails, inspect the database state without modifying data:

```bash
cd backend
python -m alembic current --verbose
python scripts/diagnose_db.py
```

## 3. Rollback Procedure (If `c0d1e2f3a4b5` Must Be Reverted)

> **Warning:** Only downgrade if no new production data depends on the new columns (`accounts.currency_id`, `accounts.currency`, `crm_price_lists.price_list_id`, `start_date`, `end_date`, `currency_id`, `crm_price_list_items.description`, `crm_opportunities.price_list_id`, `crm_opportunity_items.unit_price`, `total_price`, `currency`). Dropping columns destroys values stored in those columns.

1. **Take a fresh database backup/snapshot** before any rollback.
2. **Downgrade back to `a8b9c0d1e2f3`:**
   ```bash
   cd backend
   ENVIRONMENT=production \
   ALLOW_PRODUCTION_MIGRATIONS=true \
   TARGET_SCHEMA=public \
   ALLOW_PUBLIC_SCHEMA_MIGRATION=true \
   python -m alembic downgrade a8b9c0d1e2f3
   ```
3. **Verify revision:**
   ```bash
   python -m alembic current --verbose
   # Expected: a8b9c0d1e2f3
   ```
4. **Roll back the Render deployment** to the previous application image/commit (`0c523f0`) so `verify_alembic_schema()` expects `a8b9c0d1e2f3`.

## 4. Point-in-Time Recovery (PITR)

If a migration or subsequent application issue causes data corruption:
1. Pause/stop the Render Web Service (`revy-portal-backend`) to stop all writes.
2. Restore the PostgreSQL database from the pre-migration snapshot or Point-in-Time Recovery (PITR) timestamp taken prior to the deployment.
3. Verify `alembic_version` and table row counts after restore.
4. Redeploy the matching application version on Render.

## 5. Prohibited Actions

- **Never** run `alembic stamp` to fake a revision without executing the actual schema migration.
- **Never** drop or recreate the production database.
- **Never** disable `verify_alembic_schema()` in `backend/app/main.py`.
