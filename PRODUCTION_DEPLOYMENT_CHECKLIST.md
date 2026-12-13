# REVY Portal – Production Deployment Checklist

## 1. Pre-Deployment Checks

- [ ] Pre-migration Supabase PostgreSQL backup/snapshot created and restore procedure verified.
- [ ] Staging PostgreSQL migration & `RUN_PG_INTEGRATION_TESTS=1` executed and passed.
- [ ] `alembic current` on production confirmed as `a4b5c6d7e8f9`.
- [ ] `alembic heads` in release artifact confirmed as single head `e6f7a8b9c0d1`.
- [ ] `DATABASE_URL` configured as `revy_app_user` (Session Pooler); `MIGRATION_DATABASE_URL` configured as `revy_migration_owner` (Direct endpoint, release job only).
- [ ] `ENVIRONMENT=production`, `DEBUG=false`, strong `JWT_SECRET` (>= 32 chars), and explicit `CORS_ORIGINS` verified.
- [ ] Maintenance window announced; backend traffic paused during migration.

## 2. Deployment Commands (Windows PowerShell)

```powershell
cd backend
.\venv\Scripts\python.exe -m alembic current
.\venv\Scripts\python.exe -m alembic heads

$env:ENVIRONMENT = "production"
$env:ALLOW_PRODUCTION_MIGRATIONS = "true"
.\venv\Scripts\python.exe -m alembic upgrade head
Remove-Item Env:ALLOW_PRODUCTION_MIGRATIONS

.\venv\Scripts\python.exe -m alembic current
```

## 3. Post-Deployment Verification

- [ ] `alembic current` outputs `e6f7a8b9c0d1 (head)`.
- [ ] New tables exist: `crm_price_lists`, `crm_price_list_items`, `crm_quotations`, `crm_quotation_items`, `crm_opportunity_items`, `crm_opportunity_additional_contacts`, `breakfast_temporary_requests`.
- [ ] `crm_currencies.exchange_rate` and `crm_opportunities.currency_id` exist and are populated cleanly.
- [ ] PostgreSQL triggers (`trg_audit_logs_append_only`, `trg_audit_logs_provenance`, `trg_quotation_*`, `trg_pi_*`) and `SECURITY DEFINER` functions (`fn_activate_quotation`, `fn_deactivate_quotation`, `fn_reconcile_deactivate_pi`) exist and are owned by `revy_migration_owner`.
- [ ] `revy_app_user` can `SELECT`/`INSERT`/`UPDATE`/`DELETE` according to `PRODUCTION_DATABASE_PERMISSION_MATRIX.md`.
- [ ] Backend starts cleanly (`verify_alembic_schema()` passes) and `/api/health` returns `200 OK`.
- [ ] Smoke-test Login, Breakfast submission, BMS Beverage Log, CRM Opportunity Details/Items, and Quotation Management.

## 4. Sign-Off

- **Database Owner Approval:** ________________________  Date: ____________
- **Release Engineer Approval:** _____________________  Date: ____________
