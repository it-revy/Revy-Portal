# REVY CRM Phase 5 – Staging, Docker, Backup & Production Release Runbook

## 1. Environment & Role Separation

Never reuse `revy_migration_owner` in runtime containers or expose `MIGRATION_DATABASE_URL` to the FastAPI process.

- **Migration Owner (`revy_migration_owner`):** Used exclusively by `backend/migrate.sh` (`alembic upgrade head`).
- **Runtime User (`revy_app_user`):** Used exclusively by `DATABASE_URL` in FastAPI runtime (`NOSUPERUSER NOCREATEDB NOCREATEROLE NOBYPASSRLS`, no schema `CREATE`).
- **Template:** `backend/.env.production.example` (never commit real secrets).

## 2. Pre-Migration Backup & Recovery Point (T0)

Before running `migrate.sh` on staging or production:

1. Record current Alembic revision:
   ```bash
   MIGRATION_DATABASE_URL="$MIGRATION_DATABASE_URL" alembic current
   ```
2. Record logical backup / managed PITR snapshot timestamp (`T0`) and verify backup integrity:
   ```bash
   pg_dump "$MIGRATION_DATABASE_URL" -Fc -f "revy_pre_release_${T0}.dump"
   pg_restore --list "revy_pre_release_${T0}.dump" > /dev/null
   ```
3. **Rollback Decision Criteria:**
   - Note: `alembic downgrade` is **NOT** equivalent to a full production rollback when data backfills or trigger/constraint changes occurred.
   - If post-migration smoke tests or healthchecks fail, stop application traffic, restore from `revy_pre_release_${T0}.dump` or managed PITR snapshot `T0`, verify `alembic current`, and restart previous release image.

## 3. Staging PostgreSQL Migration & 14-Test Verification

```bash
# 1. Provision least-privilege roles (replace placeholder passwords in SQL session first)
psql "$ADMIN_POSTGRES_URL" -f backend/scripts/provision_db_roles.sql

# 2. Run Alembic release migration
cd backend
MIGRATION_DATABASE_URL="$MIGRATION_DATABASE_URL" bash migrate.sh

# 3. Execute all 14 PostgreSQL integration tests
ENVIRONMENT=staging \
DATABASE_URL="$DATABASE_URL" \
MIGRATION_DATABASE_URL="$MIGRATION_DATABASE_URL" \
JWT_SECRET="$JWT_SECRET" \
RUN_PG_INTEGRATION_TESTS=1 \
./venv/bin/pytest tests/test_pg_fail_closed_and_isolation.py \
  tests/test_pg_phase3_full_security_and_lifecycle.py \
  tests/test_post_audit_remediation.py \
  tests/test_crm_qualification_fix_and_mapping.py -v
```

## 4. Docker Staging Rehearsal Commands

```bash
docker compose -f docker-compose.yml -f docker-compose.staging.yml config
docker compose -f docker-compose.yml -f docker-compose.staging.yml --env-file .env.staging build
docker compose -f docker-compose.yml -f docker-compose.staging.yml --env-file .env.staging run --rm migrate
docker compose -f docker-compose.yml -f docker-compose.staging.yml --env-file .env.staging up -d backend frontend
curl -f http://localhost:5000/api/health
```

## 5. Playwright Browser E2E Commands

```bash
cd frontend
npm install -D @playwright/test
npx playwright install chromium
E2E_BASE_URL=http://localhost:5173 E2E_ADMIN_USER=vasudev E2E_ADMIN_PASS="<staging_password>" npx playwright test
```

## 6. Known Limitations & Risk Register

1. **Docker Engine Daemon Offline Locally:** `docker.exe` (`29.8.1`) is installed, but `//./pipe/docker_engine` is unavailable locally (`docker info` fails). Must execute Section 4 on CI/staging runner.
2. **Staging PostgreSQL Unreachable Locally:** `DATABASE_URL` / `MIGRATION_DATABASE_URL` staging credentials are absent and Neon DNS is unreachable offline. All 14 PG integration tests remain `SKIPPED` until executed on staging.
3. **Playwright Not Installed Locally:** Playwright config and spec (`frontend/playwright.config.js`, `frontend/e2e/crm.spec.js`) are prepared, awaiting `npm install -D @playwright/test` + browser install on staging runner.
4. **Frontend Lint Warnings (`318` warnings, `0` errors):** Existing `oxlint` warnings (`no-unused-vars`, React Compiler `set-state-in-effect` / `exhaustive-deps`) are non-blocking and documented for incremental cleanup.
