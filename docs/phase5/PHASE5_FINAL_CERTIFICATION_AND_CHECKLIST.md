# REVY CRM – Phase 5 Final Release Package & Certification Checklist

## 1. Release Baseline

- **Git Commit:** `61739dc` (plus Phase 5 stabilization & release artifacts)
- **Alembic Head:** `f5a6b7c8d9e0 (head)` (`0` branches)
- **Verdict:** **CONDITIONALLY READY – HOLD**
- **Handover Package:**
  - [PHASE5_STAGING_HANDOVER.md](./PHASE5_STAGING_HANDOVER.md) (execution guide & evidence register)
  - [PHASE5_EXECUTION_COMMANDS.md](./PHASE5_EXECUTION_COMMANDS.md) (exact staging commands)
  - [PHASE5_INFRASTRUCTURE_REQUIREMENTS.md](./PHASE5_INFRASTRUCTURE_REQUIREMENTS.md) (runner, PG, Docker, Playwright prerequisites)
  - [PHASE5_RELEASE_RUNBOOK.md](./PHASE5_RELEASE_RUNBOOK.md) (backup, recovery & rollback runbook)

---

## 2. Seven-Role CRM Permission Matrix (DEC-06 / DEC-07)

Verified empirically via FastAPI `TestClient` (`test_seven_role_crm_rbac_permission_matrix` & `test_rbac_coordinator_account_create_exec_coord_activate_and_director_settings`):

| Role | Account Create | Draft Quotation Create | Quotation Activate / PI Issue | PI Print (`/html`) | Company Settings Update | CRM Audit Logs & Export |
|---|---|---|---|---|---|---|
| `CRM_ADMIN` | Allow (`201`) | Allow (`201`) | Allow (`200`) | Allow (`200`) | Allow (`200`) | **Allow (`200`)** |
| `IT_ADMIN` | Allow (`201`) | Allow (`201`) | Allow (`200`) | Allow (`200`) | Allow (`200`) | Reject (`403`) |
| `DIRECTOR` | Allow (`201`) | Allow (`201`) | Allow (`200`) | Allow (`200`) | Allow (`200`) | Reject (`403`) |
| `CRM_SALES_MANAGER` | Allow (`201`) | Allow (`201`) | Allow (`200`) | Allow (`200`) | Reject (`403`) | Reject (`403`) |
| `CRM_SALES_EXECUTIVE` | Allow (`201`) | Allow (`201`) | Allow (`200`) | Allow (`200`) | Reject (`403`) | Reject (`403`) |
| `CRM_SALES_COORDINATOR` | Allow (`201`) | Allow (`201`) | Allow (`200`) | Allow (`200`) | Reject (`403`) | Reject (`403`) |
| `CRM_FINANCE_MANAGER` | **Reject (`403`)** | **Reject (`403`)** | **Reject (`403`)** | Allow (`200`) | Reject (`403`) | Reject (`403`) |

- **Unauthenticated PI Print:** Rejected (`401`).
- **Audit Separation (DEC-07):** `CRM_ADMIN`-only user rejected (`403`) on Breakfast audit logs (`/api/v1/audit-logs`).

---

## 3. PostgreSQL Integration Test Inventory (15 Gated Tests)

All 15 tests require `RUN_PG_INTEGRATION_TESTS=1` and authorized staging PostgreSQL credentials (`DATABASE_URL` as `revy_app_user`, `MIGRATION_DATABASE_URL` as `revy_migration_owner`):

1. `test_pg_fail_closed_and_isolation.py::TestAuthorizedPostgresIsolationIntegration::test_isolated_schema_alembic_lifecycle_and_cleanup`
2. `test_pg_phase3_full_security_and_lifecycle.py::TestStage2PostgresIsolation::test_stage2_full_isolation_lifecycle_zero_public_objects_and_downgrade`
3. `test_pg_phase3_full_security_and_lifecycle.py::TestStage2PostgresIsolation::test_stage2_multi_schema_non_interference`
4. `test_pg_phase3_full_security_and_lifecycle.py::TestStage2PostgresIsolation::test_stage2_cleanup_refuses_invalid_oid_owner_db_and_name_on_real_pg`
5. `test_pg_phase3_full_security_and_lifecycle.py::TestStage3PostgresTriggers::test_audit_append_only_and_provenance_triggers`
6. `test_pg_phase3_full_security_and_lifecycle.py::TestStage3PostgresTriggers::test_quotation_insert_guard_immutable_item_and_transition_triggers`
7. `test_pg_phase3_full_security_and_lifecycle.py::TestStage4SecurityDefinerValidation::test_security_definer_catalog_ownership_search_path_and_acl`
8. `test_pg_phase3_full_security_and_lifecycle.py::TestStage4SecurityDefinerValidation::test_security_definer_immune_to_search_path_shadowing`
9. `test_pg_phase3_full_security_and_lifecycle.py::TestStage5LeastPrivilegeMatrix::test_roles_schema_ownership_and_complete_71_table_privilege_matrix`
10. `test_pg_phase3_full_security_and_lifecycle.py::TestStage6CommercialLifecycleAndConcurrency::test_full_commercial_lifecycle_and_account_parent_dec04_as_app_user`
11. `test_pg_phase3_full_security_and_lifecycle.py::TestStage6CommercialLifecycleAndConcurrency::test_concurrent_activation_race_safety_on_real_pg`
12. `test_pg_phase3_full_security_and_lifecycle.py::TestStage7And8AuditAndRuntimeSeparation::test_stage7_audit_separation_and_rbac_on_real_pg`
13. `test_pg_phase3_full_security_and_lifecycle.py::TestStage7And8AuditAndRuntimeSeparation::test_stage8_runtime_app_user_read_only_startup_and_wrong_revision_fail_closed`
14. `test_phase3_commercial_and_security.py::test_authorized_postgres_phase3_triggers_and_security_definer`
15. `test_crm_qualification_fix_and_mapping.py::test_postgresql_qualification_without_outer_join_error`

---

## 4. Production Deployment Checklist (Requires Explicit Go Approval)

- [ ] Provision `revy_migration_owner` and `revy_app_user` using `backend/scripts/provision_db_roles.sql` with rotated strong passwords.
- [ ] Populate `.env.staging` / `.env.production` from `backend/.env.production.example` (`ENVIRONMENT=staging|production`, `JWT_SECRET` >= 32 chars, no `MIGRATION_DATABASE_URL` in runtime container).
- [ ] Capture verified `pg_dump` / PITR snapshot `T0` and verify integrity (`pg_restore --list`).
- [ ] Execute `backend/migrate.sh` using `revy_migration_owner` (`alembic upgrade head` -> `f5a6b7c8d9e0`).
- [ ] Execute all `15/15` PostgreSQL integration tests on staging (`RUN_PG_INTEGRATION_TESTS=1`).
- [ ] Build & start staging containers via `docker compose -f docker-compose.yml -f docker-compose.staging.yml --env-file .env.staging up -d` and verify `/api/health`.
- [ ] Install Playwright Chromium and pass `frontend/e2e/crm.spec.js` against live staging.
- [ ] Obtain explicit Go/No-Go sign-off before any production migration or cutover.
