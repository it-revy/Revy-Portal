# REVY CRM – Phase 5 Staging Handover Guide

**Release Candidate Decision:** **DEVELOPMENT COMPLETE – STAGING VERIFICATION PENDING**  
**Alembic Target Head:** `f5a6b7c8d9e0 (head)`  
**Scope:** Authorized Staging Infrastructure Execution Only (Do **NOT** execute against Production)  
**Team Playbook:** See [PHASE5_TEAM_EXECUTION_PLAYBOOK.md](./PHASE5_TEAM_EXECUTION_PLAYBOOK.md) for DBA, DevOps, and QA checklists, approval gates, and the evidence collection template.

---

## 1. Security & Isolation Guardrails

1. Never commit `.env.staging` or `.env.production` to Git, and never print passwords, `JWT_SECRET`, `DATABASE_URL`, or `MIGRATION_DATABASE_URL` in terminal logs or reports.
2. Always separate database identities:
   - `revy_migration_owner`: Used **only** by `MIGRATION_DATABASE_URL` in `backend/migrate.sh` (`alembic upgrade head`).
   - `revy_app_user`: Used **only** by `DATABASE_URL` in the FastAPI runtime (`NOSUPERUSER NOCREATEDB NOCREATEROLE NOBYPASSRLS`, no `CREATE` on `public`).
3. Never connect staging scripts, `RUN_PG_INTEGRATION_TESTS=1`, or recovery rehearsals to production databases.

---

## 2. Workstream Execution Guides

### Workstream A & B – Staging PostgreSQL, Role Provisioning, Migrations & 15 PG Tests
1. **Configure `.env.staging`** from `backend/.env.production.example` with `ENVIRONMENT=staging`, `DEBUG=false`, a strong `JWT_SECRET` (>= 32 random chars), `DATABASE_URL` (`revy_app_user`), and `MIGRATION_DATABASE_URL` (`revy_migration_owner`).
2. **Provision Roles:** Run `backend/scripts/provision_db_roles.sql` as an authorized database admin, immediately rotating placeholder passwords via `ALTER ROLE ... WITH PASSWORD ...`.
3. **Capture Baseline `T0`:** Record `alembic current` and take a verified logical/PITR backup before running migrations.
4. **Execute Migrations:** Run `backend/migrate.sh` using `MIGRATION_DATABASE_URL` (`alembic upgrade head` -> `f5a6b7c8d9e0`).
5. **Run All 15 PostgreSQL Integration Tests:** Set `RUN_PG_INTEGRATION_TESTS=1` and execute the 4 PG test modules to verify schema isolation, Alembic upgrade/downgrade, append-only audit triggers, quotation/PI immutability triggers, `SECURITY DEFINER` search-path immunity, 71-table least-privilege grants, concurrent activation locking, and outer-join-safe lead qualification.

### Workstream C & D – Docker Build, Staging Deployment & Health Checks
1. **Validate Configuration:** Run `docker compose -f docker-compose.yml -f docker-compose.staging.yml --env-file .env.staging config`.
2. **Build Images:** Build `backend` (`backend/Dockerfile`, Python 3.10 + `uvicorn`) and `frontend` (`frontend/Dockerfile`, Node 20 build -> Nginx Alpine serving SPA & proxying `/api/` to `http://backend:5000/api/`).
3. **Run One-Shot Migration Job:** Execute `migrate` service (`profile: release`), which runs `backend/migrate.sh` independently of runtime API startup.
4. **Start Runtime Services:** Start `backend` and `frontend` (`backend` receives `DATABASE_URL` for `revy_app_user` and explicitly clears `MIGRATION_DATABASE_URL=""`).
5. **Verify Health & Logs:** Confirm `http://localhost:5000/api/health` returns HTTP `200`, frontend responds on port `5173` (or configured `FRONTEND_PORT`), and container logs contain no leaked secrets.

### Workstream E – Playwright Real-Browser E2E
1. **Prerequisites:** Node.js 20+, `npm`, and Chromium dependencies installed on the staging runner.
2. **Install Runner:** Inside `frontend/`, install `@playwright/test` and Chromium (`npx playwright install chromium`).
3. **Execute E2E Suite:** Point `E2E_BASE_URL` at the running staging frontend and supply staging test credentials (`E2E_ADMIN_USER`, `E2E_ADMIN_PASS`, `E2E_FINANCE_USER`, `E2E_FINANCE_PASS`) to run `frontend/e2e/crm.spec.js`.
4. **Collect Evidence:** Archive Playwright HTML report (`frontend/playwright-report/`), failure screenshots, and traces (`frontend/test-results/`).

### Workstream F – Staging Backup, Recovery & Rollback Rehearsal
1. **Pre-Migration Backup (`T0`):** Execute `pg_dump` custom-format archive (`-Fc`) or managed PITR snapshot `T0` and verify archive readability with `pg_restore --list`.
2. **Rehearsal & Failure Simulation:** Execute staging migration, verify app startup/data integrity, simulate a controlled staging failure, and restore from `T0` (`pg_restore` / PITR).
3. **Post-Recovery Validation:** Confirm `alembic current` matches expected `T0` revision, row counts match baseline, and FastAPI `/api/health` + smoke checks succeed.
4. **Rollback Criteria:** `alembic downgrade` alone is **not** a complete rollback when data backfills or triggers changed; production rollback requires restoring from snapshot `T0` and redeploying the previous container image.

---

## 3. Execution Evidence Register

| Workstream | Execution Command | Responsible Team | Required Access | Expected Result | Actual Result | Evidence Location | Final Status |
|---|---|---|---|---|---|---|---|
| App-Layer Backend Suite (`348` non-PG) | `cd backend; $env:TESTING="1"; .\venv\Scripts\python.exe -m pytest tests/ -q` | Engineering (Done) | Local workspace | `348 passed, 0 failed` (`15` PG skipped) | `348 passed, 0 failed, 15 skipped` | Phase 5 Finalization Report (`task-879`) | **PASSED** |
| App-Layer Frontend Suite, Lint & Build | `node --test frontend/src/__tests__/*` + `npm run lint` + `npm run build` | Engineering (Done) | Local workspace | `57/57` pass, `0` lint errors, build ok | `57/57` pass, `0` errors (`318` warn), build ok | Phase 5 Finalization Report (`steps/880`) | **PASSED** |
| PG Role Provisioning | `psql "$ADMIN_POSTGRES_URL" -f backend/scripts/provision_db_roles.sql` | Infra / DBA | Staging PG Admin | `revy_migration_owner` & `revy_app_user` provisioned | Not executed (`psql`/PG unavailable) | Pending staging DBA log | **BLOCKED** |
| PG Alembic Migration (`f5a6b7c8d9e0`) | `cd backend && MIGRATION_DATABASE_URL="$MIGRATION_DATABASE_URL" bash migrate.sh` | Infra / DevOps | `revy_migration_owner` | Upgrades cleanly to `f5a6b7c8d9e0` | Not executed (no staging PG) | Pending staging migration log | **BLOCKED** |
| 15 PG Integration & Security Tests | `RUN_PG_INTEGRATION_TESTS=1 ./venv/bin/pytest ...` | Infra / QA | Staging PG (`revy_app_user` + `revy_migration_owner`) | `15/15` PG tests passed | `0/15` executed (`15 skipped`) | Pending staging pytest log | **BLOCKED** |
| Docker Staging Build & Healthcheck | `docker compose -f docker-compose.yml -f docker-compose.staging.yml --env-file .env.staging up -d` | DevOps | Docker Engine + Compose v2 | Containers healthy, `/api/health` `200` | Not executed (daemon offline) | Pending runner console/health log | **BLOCKED** |
| Playwright Browser E2E | `cd frontend && npx playwright test` | QA / DevOps | Live staging URL + Chromium | All critical E2E workflows pass | Not executed (Playwright/staging absent) | `frontend/playwright-report/` (pending) | **BLOCKED** |
| Staging Backup & PITR Rehearsal | `pg_dump -Fc` -> `pg_restore --list` -> restore `T0` | Infra / DBA | Staging PG backup/PITR access | Clean backup, restore & `T0` verification | Not executed (no staging PG) | Pending backup/restore log | **BLOCKED** |
