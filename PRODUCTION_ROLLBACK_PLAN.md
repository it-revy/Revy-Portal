# REVY Portal – Production Rollback Plan

## 1. Primary Recovery Policy

**Alembic `downgrade` alone CANNOT restore production data once data backfills or `REVOKE`/`GRANT` matrices have executed.**  
If a migration fails mid-flight or application verification fails post-deployment, **restore the Supabase PostgreSQL database from the pre-migration snapshot backup** as the primary recovery mechanism.

## 2. Migration Reversibility Assessment

| Revision | Safe Schema Downgrade? | Data Loss / Irreversible Effects |
|---|---|---|
| `e6f7a8b9c0d1` (Merge) | Yes (no-op) | None; PostgreSQL grants remain until `e4f5a6b7c8d9` or manual `REVOKE` |
| `f5a6b7c8d9e0` | Yes if empty | Drops `breakfast_temporary_requests` and any rows created post-deploy |
| `e4f5a6b7c8d9` | **Partial** | Drops triggers/functions/new columns, **does NOT restore prior role grants**; `REVOKE`/`GRANT` requires backup or explicit grant script |
| `d3e4f5a6b7c8` | **Partial** | Drops new columns/constraints; **does NOT revert** normalized quotation statuses (`Activated`/`Deactivated`) |
| `c2d3e4f5a6b7` | **Partial** | Drops trigger and 4 columns; **does NOT revert** `audit_logs.application = 'CRM'` backfill |
| `b1c2d3e4f5a6` | Yes | Drops 19 new structured address columns; legacy `address`/`billing_address`/`shipping_address` remain intact |
| `d5e6f7a8b9c0` | **Partial** | Drops `exchange_rate`, `currency_id`, `crm_opportunity_additional_contacts`; **does NOT revert** `WWT` normalization or inserted `crm_currencies` rows |
| `c4d5e6f7a8b9` | Yes | Reverts `quantity` to `Numeric(18,4)`; rounded integers remain rounded |
| `b3c4d5e6f7a8` | Yes if empty | Drops `crm_opportunity_items` |
| `a2b3c4d5e6f7` | Yes if empty | Drops `crm_price_lists`, `crm_price_list_items`, `crm_quotations`, `crm_quotation_items` |

## 3. Staging Backup & Restore Procedure (Pre-Production Gate)

> **Execution Status:** **Not Executed Locally (Blocked)** — No staging PostgreSQL server (`STAGING_DATABASE_URL` `<missing>`) or local `pg_dump`/`pg_restore` binary is available in this environment. Must be executed against staging before production deployment.

```powershell
# 1. Create compressed logical backup using MIGRATION_DATABASE_URL (Direct endpoint)
pg_dump "$env:MIGRATION_DATABASE_URL" -Fc -f "revy_staging_pre_migration.dump"

# 2. Restore into an isolated verification database
pg_restore --clean --if-exists --no-owner -d "$env:TEST_DATABASE_URL" "revy_staging_pre_migration.dump"

# 3. Verify restored revision and non-CRM row counts
cd backend
.\venv\Scripts\python.exe -m alembic current
```

## 4. Emergency Recovery Steps

1. Immediately stop the backend application service to halt writes.
2. Restore Supabase PostgreSQL from the pre-migration backup snapshot.
3. Verify `alembic current` equals `a4b5c6d7e8f9`.
4. Redeploy the previous backend/frontend release container matching `a4b5c6d7e8f9`.
5. Run health check (`/api/health`) and smoke-test Breakfast, BMS, Auth, and CRM.
