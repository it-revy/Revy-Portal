# REVY CRM – Phase 5 Staging Infrastructure Requirements

## 1. Software & Runner Prerequisites

| Component | Required Version / Tooling | Purpose |
|---|---|---|
| **PostgreSQL** | PostgreSQL 15+ (managed Neon or isolated staging PG 15 Alpine) + `psql`, `pg_dump`, `pg_restore` | Role provisioning, migrations, 15 PG integration tests, backup/PITR rehearsal |
| **Docker** | Docker Engine (running daemon) + Docker Compose v2 (`docker compose`) | Building `backend/Dockerfile` & `frontend/Dockerfile` and running `docker-compose.staging.yml` |
| **Python** | Python 3.10+ (`backend/requirements.txt` installed in `backend/venv`) | Running `backend/migrate.sh` and `pytest` PG integration suite |
| **Node.js & Playwright** | Node.js 20+, `npm`, `@playwright/test`, Chromium + OS browser libraries | Running `frontend/e2e/crm.spec.js` against live staging URL |

---

## 2. Database Role & Privilege Requirements

Provisioned via `backend/scripts/provision_db_roles.sql`:

| Role | Purpose | Required Constraints |
|---|---|---|
| `revy_migration_owner` | Owns `public` schema, tables, sequences, triggers, and `SECURITY DEFINER` functions; executes `backend/migrate.sh` | Non-superuser; used **only** in `MIGRATION_DATABASE_URL` |
| `revy_app_user` | Runtime FastAPI application connection (`DATABASE_URL`) | `NOSUPERUSER NOCREATEDB NOCREATEROLE NOBYPASSRLS`, `REVOKE CREATE ON SCHEMA public`, least-privilege table/sequence grants only |

---

## 3. Required Staging Environment Variables

| Variable | Owner | Required Setting |
|---|---|---|
| `ENVIRONMENT` | DevOps | `staging` (triggers `validate_production_security()` fail-closed checks) |
| `DEBUG` | DevOps | `false` |
| `DATABASE_URL` | DBA / DevOps | PostgreSQL URL for `revy_app_user` (never `revy_migration_owner` or `postgres`) |
| `MIGRATION_DATABASE_URL` | DBA / DevOps | PostgreSQL URL for `revy_migration_owner` (passed only to `migrate` job, cleared in runtime `backend`) |
| `JWT_SECRET` | Security / DevOps | Cryptographically random secret >= 32 characters (default values rejected) |
| `CORS_ORIGINS` | DevOps | Explicit staging frontend origin(s) |
| `RUN_PG_INTEGRATION_TESTS` | QA / DevOps | `1` during staging PG test execution only (never in production) |
| `E2E_BASE_URL` / E2E credentials | QA | Live staging frontend URL and isolated staging test user credentials |

---

## 4. Network & Security Boundaries

1. **Staging Isolation:** Staging DB and containers must have zero network path or credential overlap with production.
2. **Health Endpoint:** Runtime readiness requires HTTP `200` on `GET /api/health` (`backend/Dockerfile` & `docker-compose.staging.yml`).
3. **Frontend Proxy:** `frontend/Dockerfile` Nginx config proxies `/api/` to `http://backend:5000/api/` inside the Compose network.
