# REVY Portal – Production Migration Guide (Render Free + Supabase)

> **CRITICAL:** Do NOT run production migrations without a verified backup and explicit operator approval. Never use `alembic stamp` to bypass missing migrations.

## 1. Pre-Migration Backup (Required)

### Option A: `pg_dump` via `backend/scripts/backup_pg.ps1` (Recommended)
1. Ensure PostgreSQL client tools (`pg_dump`) are installed on Windows 11 (e.g., via PostgreSQL installer or `winget install PostgreSQL.PostgreSQL`).
2. Run from repository root in PowerShell:
   ```powershell
   $env:MIGRATION_DATABASE_URL = "postgresql+psycopg2://postgres.<project-ref>:<PASSWORD>@aws-0-<region>.pooler.supabase.com:5432/postgres?sslmode=require"
   powershell -NoProfile -ExecutionPolicy Bypass -File backend\scripts\backup_pg.ps1
   ```
3. Confirm the script outputs `SUCCESS: Verified backup at ... (<bytes> bytes)` and note the backup file path.

### Option B: Supabase Dashboard Backup / Snapshot
If `pg_dump` is not installed locally, create/verify a fresh backup or Point-in-Time Recovery (PITR) checkpoint in the **Supabase Dashboard → Database → Backups** before proceeding.

## 2. Dry-Run Pre-Flight Check

Run the Windows migration runner in `-DryRun` mode first (connects read-only, checks current revision and expected head `c0d1e2f3a4b5`, makes no changes):

```powershell
$env:ENVIRONMENT = "production"
$env:ALLOW_PRODUCTION_MIGRATIONS = "true"
$env:TARGET_SCHEMA = "public"
$env:ALLOW_PUBLIC_SCHEMA_MIGRATION = "true"
$env:MIGRATION_DATABASE_URL = "postgresql+psycopg2://postgres.<project-ref>:<PASSWORD>@aws-0-<region>.pooler.supabase.com:5432/postgres?sslmode=require"

powershell -NoProfile -ExecutionPolicy Bypass -File backend\scripts\run_migration.ps1 -BackupFile "backend\data_backups\<your_backup_file>.dump" -DryRun
```

## 3. Execute Production Migration

Once pre-flight checks pass and backup is confirmed:

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File backend\scripts\run_migration.ps1 -BackupFile "backend\data_backups\<your_backup_file>.dump"
```

*(If using a verified Supabase Dashboard backup instead of a local `pg_dump` file, pass `-ConfirmBackup` and type `YES` when prompted.)*

Expected output:
- `Running upgrade a8b9c0d1e2f3 -> b9c0d1e2f3a4`
- `Running upgrade b9c0d1e2f3a4 -> c0d1e2f3a4b5`
- `SUCCESS: Database migrated and verified at head c0d1e2f3a4b5.`

## 4. Clean Up Shell Secrets & Redeploy on Render Free

```powershell
Remove-Item Env:MIGRATION_DATABASE_URL -ErrorAction SilentlyContinue
Remove-Item Env:ALLOW_PRODUCTION_MIGRATIONS -ErrorAction SilentlyContinue
```

Then in **Render Dashboard → `revy-portal-backend`**:
1. Verify runtime environment variables: `ENVIRONMENT=production`, `DEBUG=false`, `TARGET_SCHEMA=public`, `ALLOW_PUBLIC_SCHEMA_MIGRATION=true`, `DATABASE_URL`, `JWT_SECRET`, `CORS_ORIGINS`.
2. Trigger **Manual Deploy → Deploy latest commit** (or push `master`).
3. Verify startup logs show `Verified PostgreSQL Alembic schema revision(s): ['c0d1e2f3a4b5']` and `/api/health` returns HTTP `200`.
