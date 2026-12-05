# REVY CRM – Phase 5 Exact Staging Execution Commands

> **Warning:** Run these commands **only** on an authorized staging environment. Never point `DATABASE_URL` or `MIGRATION_DATABASE_URL` at production. Never commit `.env.staging`.

---

## 1. Prepare Staging Environment File (No Secrets in Git)

```bash
cp backend/.env.production.example .env.staging
# Edit .env.staging securely to populate:
#   ENVIRONMENT=staging
#   DEBUG=false
#   DATABASE_URL=postgresql+psycopg2://revy_app_user:<APP_USER_PASSWORD>@<pooler-host>/<db_name>?sslmode=require
#   MIGRATION_DATABASE_URL=postgresql+psycopg2://revy_migration_owner:<MIGRATION_OWNER_PASSWORD>@<direct-host>/<db_name>?sslmode=require
#   JWT_SECRET=<MIN_32_CHAR_RANDOM_SECRET>
#   CORS_ORIGINS=https://<staging-frontend-host>
```

---

## 2. Staging PostgreSQL Role Provisioning & Pre-Migration Backup (`T0`)

```bash
set -euo pipefail
set -a && source .env.staging && set +a

# 1. Record current Alembic revision (if already initialized) and timestamp T0
export T0="$(date -u +%Y%m%dT%H%M%SZ)"
echo "Staging recovery baseline T0=${T0}"

# 2. Capture pre-migration logical backup and verify archive integrity
pg_dump "$MIGRATION_DATABASE_URL" -Fc -f "revy_staging_pre_release_${T0}.dump"
pg_restore --list "revy_staging_pre_release_${T0}.dump" > /dev/null

# 3. Provision least-privilege roles (replace placeholder passwords in SQL session immediately after)
psql "$ADMIN_POSTGRES_URL" -f backend/scripts/provision_db_roles.sql
```

---

## 3. Staging Alembic Migration Execution

```bash
cd backend
MIGRATION_DATABASE_URL="$MIGRATION_DATABASE_URL" bash migrate.sh
MIGRATION_DATABASE_URL="$MIGRATION_DATABASE_URL" alembic current
cd ..
```

Expected output: `f5a6b7c8d9e0 (head)`.

---

## 4. Execute All 15 PostgreSQL Integration & Security Tests

```bash
cd backend
ENVIRONMENT=staging \
DATABASE_URL="$DATABASE_URL" \
MIGRATION_DATABASE_URL="$MIGRATION_DATABASE_URL" \
JWT_SECRET="$JWT_SECRET" \
RUN_PG_INTEGRATION_TESTS=1 \
./venv/bin/pytest \
  tests/test_pg_fail_closed_and_isolation.py \
  tests/test_pg_phase3_full_security_and_lifecycle.py \
  tests/test_post_audit_remediation.py \
  tests/test_crm_qualification_fix_and_mapping.py \
  -v --tb=short
cd ..
```

---

## 5. Docker Staging Build, Migration Job & Runtime Health Checks

```bash
# 1. Validate merged Compose configuration
docker compose -f docker-compose.yml -f docker-compose.staging.yml --env-file .env.staging config --quiet

# 2. Build backend & frontend images
docker compose -f docker-compose.yml -f docker-compose.staging.yml --env-file .env.staging build

# 3. Run dedicated one-shot Alembic migration container (revy_migration_owner)
docker compose -f docker-compose.yml -f docker-compose.staging.yml --env-file .env.staging run --rm migrate

# 4. Start runtime containers (backend uses revy_app_user with MIGRATION_DATABASE_URL cleared)
docker compose -f docker-compose.yml -f docker-compose.staging.yml --env-file .env.staging up -d backend frontend

# 5. Verify health checks & container logs (confirm no secrets logged)
docker compose -f docker-compose.yml -f docker-compose.staging.yml ps
curl -fsS http://localhost:5000/api/health
curl -fsSI http://localhost:5173/ | head -n 5
docker compose -f docker-compose.yml -f docker-compose.staging.yml logs --tail=50 backend
```

---

## 6. Playwright Real-Browser E2E Execution

```bash
cd frontend
npm ci
npm install -D @playwright/test
npx playwright install chromium

E2E_BASE_URL="http://localhost:5173" \
E2E_ADMIN_USER="vasudev" \
E2E_ADMIN_PASS="<STAGING_ADMIN_PASSWORD>" \
E2E_FINANCE_USER="<STAGING_FINANCE_USER>" \
E2E_FINANCE_PASS="<STAGING_FINANCE_PASSWORD>" \
npx playwright test
cd ..
```

Artifacts generated:
- HTML report: `frontend/playwright-report/index.html`
- Failure traces/screenshots: `frontend/test-results/`

---

## 7. Staging Recovery Rehearsal (From `T0` Backup)

```bash
# Restore verified T0 dump into an isolated staging target/rehearsal DB
pg_restore --clean --if-exists --no-owner --dbname="$STAGING_RECOVERY_TARGET_URL" "revy_staging_pre_release_${T0}.dump"

# Verify Alembic revision and backend startup against restored DB
cd backend
DATABASE_URL="$STAGING_RECOVERY_TARGET_URL" alembic current
cd ..
```
