# REVY CRM – Phase 5 Team Execution Playbook (DBA, DevOps & QA)

**Release Baseline:** Git `61739dc` | Alembic Head `f5a6b7c8d9e0`  
**Current Release Verdict:** **DEVELOPMENT COMPLETE – STAGING VERIFICATION PENDING**  
**Scope:** Authorized Staging Infrastructure Only (Never run against Production)

---

## 1. Team Responsibility Checklists

### 1.1 DBA Execution Checklist (`REM-01`, `REM-02`, `REM-03`, `REM-06`)
- [ ] **Confirm Isolated Staging DB:** Verify target database host/name is staging (never production).
- [ ] **Create Roles & 71-Table Grants (`REM-01` — Explicit Approval Required):**
  - Execute `backend/scripts/provision_db_roles.sql` using `$ADMIN_POSTGRES_URL`.
  - Immediately rotate placeholder passwords inside the session:
    `ALTER ROLE revy_migration_owner WITH PASSWORD '<STRONG_OWNER_PW>';`
    `ALTER ROLE revy_app_user WITH PASSWORD '<STRONG_APP_PW>';`
  - Verify `revy_app_user` has `NOSUPERUSER NOCREATEDB NOCREATEROLE NOBYPASSRLS` and zero `CREATE` privilege on schema `public`.
- [ ] **Capture & Verify T0 Backup (`REM-01` — Safe Read/Dump):**
  - `export T0="$(date -u +%Y%m%dT%H%M%SZ)"`
  - `pg_dump "$MIGRATION_DATABASE_URL" -Fc -f "revy_staging_pre_release_${T0}.dump"`
  - `pg_restore --list "revy_staging_pre_release_${T0}.dump" > /dev/null`
- [ ] **Run Alembic Migration (`REM-02` — Explicit Approval Required):**
  - `cd backend && MIGRATION_DATABASE_URL="$MIGRATION_DATABASE_URL" bash migrate.sh`
  - Verify `MIGRATION_DATABASE_URL="$MIGRATION_DATABASE_URL" alembic current` returns `f5a6b7c8d9e0 (head)`.
- [ ] **Execute All 15 PostgreSQL Integration & Security Tests (`REM-03` — Safe Staging Test):**
  - `RUN_PG_INTEGRATION_TESTS=1` with `DATABASE_URL` (`revy_app_user`) and `MIGRATION_DATABASE_URL` (`revy_migration_owner`):
    `./venv/bin/pytest tests/test_pg_fail_closed_and_isolation.py tests/test_pg_phase3_full_security_and_lifecycle.py tests/test_post_audit_remediation.py tests/test_crm_qualification_fix_and_mapping.py -v --tb=short`
  - Verify `15/15` PG tests pass (append-only audit triggers, quotation/PI immutability triggers, `SECURITY DEFINER` search-path immunity, 71-table least privilege, concurrent activation, parent address lock).
- [ ] **Perform Isolated Restore & PITR Rehearsal (`REM-06` — Explicit Approval Required, Isolated DB Only):**
  - Restore `revy_staging_pre_release_${T0}.dump` into a **separate** `$STAGING_RECOVERY_TARGET_URL` (never overwrite the primary staging DB).
  - Verify `alembic current`, record counts, and PITR timestamp recovery (if provider supports PITR).

---

### 1.2 DevOps Execution Checklist (`REM-04`)
- [ ] **Verify Runner Prerequisites:** Docker Engine running + Docker Compose v2 (`docker compose version`).
- [ ] **Configure Staging Secrets (Never Commit `.env.staging`):**
  - Copy `backend/.env.production.example` to `.env.staging`.
  - Set `ENVIRONMENT=staging`, `DEBUG=false`, strong `JWT_SECRET` (>= 32 chars), `DATABASE_URL` (`revy_app_user`), `MIGRATION_DATABASE_URL` (`revy_migration_owner`), and explicit `CORS_ORIGINS`.
- [ ] **Validate & Build Images (Safe):**
  - `docker compose -f docker-compose.yml -f docker-compose.staging.yml --env-file .env.staging config --quiet`
  - `docker compose -f docker-compose.yml -f docker-compose.staging.yml --env-file .env.staging build`
- [ ] **Run Separate Migration Job (Explicit Approval Required):**
  - Self-contained Compose PG: `docker compose -f docker-compose.yml -f docker-compose.staging.yml --env-file .env.staging run --rm migrate`
  - External managed PG (e.g., Neon): add `--no-deps` so Compose does not start a local `postgres` container.
- [ ] **Start Runtime Stack & Verify Health (Safe):**
  - `docker compose -f docker-compose.yml -f docker-compose.staging.yml --env-file .env.staging up -d backend frontend`
  - Confirm `backend` clears `MIGRATION_DATABASE_URL` and connects as `revy_app_user`.
  - Verify `curl -fsS http://localhost:5000/api/health` (`200 OK`) and frontend port `5173`.
  - Inspect `docker compose -f docker-compose.yml -f docker-compose.staging.yml logs --tail=100 backend` for errors or leaked secrets.

---

### 1.3 QA Execution Checklist (`REM-05`)
- [ ] **Install Playwright & Chromium on Staging Runner:**
  - `cd frontend && npm ci && npm install -D @playwright/test && npx playwright install chromium`
- [ ] **Configure Staging URL & Test Accounts:**
  - Set `E2E_BASE_URL`, `E2E_ADMIN_USER`, `E2E_ADMIN_PASS`, `E2E_FINANCE_USER`, `E2E_FINANCE_PASS`.
- [ ] **Execute Browser E2E Suite:**
  - `npx playwright test` (runs `frontend/e2e/crm.spec.js` against `E2E_BASE_URL`).
  - Also manually or via extended spec verify: Account parent address copy/change confirmation, Lead qualification, Draft/Version/Activate/Discount/Deactivate, PI snapshots & print, Commercial Workspace `ACTIVE`/`ISSUED` filters, 7-role RBAC, and CRM Audit Logs.
- [ ] **Retain Evidence:** Archive `frontend/playwright-report/index.html` and `frontend/test-results/` screenshots/traces.

---

## 2. Consolidated REM-01 to REM-06 Execution & Approval Tracker

| Task | Team | Required Access | Prerequisites | Safe vs. Approval-Required | Expected Result | Failure Handling | Evidence to Retain |
|---|---|---|---|---|---|---|---|
| **REM-01** | DBA | Staging PG Admin | Isolated staging PG up | **Approval Required** (role DDL) / **Safe** (`pg_dump`) | Both roles created, 71-table least privilege verified, `T0` dump valid | Abort before migration; fix role SQL & re-verify grants | `provision_db_roles` output, `pg_restore --list` log |
| **REM-02** | DBA | `revy_migration_owner` | REM-01 + `T0` dump complete | **Approval Required** (`migrate.sh`) | `alembic current` == `f5a6b7c8d9e0 (head)` | Halt deploy; inspect error; restore `T0` if schema partial | `migrate.sh` & `alembic current` output |
| **REM-03** | DBA / QA | `revy_app_user` + `revy_migration_owner` | REM-02 complete | **Safe** (staging test suite) | `15/15` PG tests passed, `0` skipped | Investigate root cause; fix defect or config; re-run all 15 | Full `pytest -v` output log |
| **REM-04** | DevOps | Docker runner + `.env.staging` | REM-02 complete | **Safe** (`build`/`up`) / **Approval** (`migrate` job) | Containers healthy, `/api/health` `200`, no secret leaks | Capture container logs; roll back image if unhealthy | `docker compose ps`, `curl` output, backend logs |
| **REM-05** | QA | Staging URL + test logins | REM-04 healthy | **Safe** (staging E2E) | All `crm.spec.js` & Phase D flows pass | Attach screenshot/trace; log defect; re-test after fix | `frontend/playwright-report/`, traces/screenshots |
| **REM-06** | DBA | Staging backup/PITR target | `T0` dump + REM-02 complete | **Approval Required** (isolated recovery DB only) | Restore succeeds, `alembic current` & counts match | Fix backup/restore script before prod Go | Restore log, timing, `alembic current` & count diff |

---

## 3. Infrastructure Dependency Register

| Dependency | Owner | Needed For | Current State |
|---|---|---|---|
| Isolated Staging PostgreSQL 15+ instance + `psql`/`pg_dump`/`pg_restore` | DBA / Infra | REM-01, REM-02, REM-03, REM-06 | **Unavailable locally** |
| Separate `revy_migration_owner` & `revy_app_user` credentials + strong `JWT_SECRET` | DBA / Security | REM-01..REM-04 | **Unavailable locally** |
| Running Docker Engine + Docker Compose v2 runner | DevOps | REM-04 | **Unavailable locally** (daemon offline) |
| Node.js 20+ runner with `@playwright/test` + Chromium & staging accounts | QA / DevOps | REM-05 | **Unavailable locally** |

---

## 4. Staging Evidence Collection Template

```markdown
# Staging Execution Evidence Record
- **Date / UTC Timestamp:**
- **Operator (Team / Name):**
- **Git Commit:** `61739dc`
- **Alembic Head:** `f5a6b7c8d9e0`
- **Target Staging Host / DB Identifier (NO SECRETS):**

| Task | Command Executed | Exit Code | Result (`PASSED`/`FAILED`) | Artifact / Log Path | Notes |
|---|---|---:|---|---|---|
| REM-01 | | | | | |
| REM-02 | | | | | |
| REM-03 | | | | | |
| REM-04 | | | | | |
| REM-05 | | | | | |
| REM-06 | | | | | |
```
