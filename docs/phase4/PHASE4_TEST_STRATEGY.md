# Phase 4 — Candidate Test Strategy & Verification Standards *(Pre-Approval)*

## 1. Mandatory Quality Gates Established by Phase 3

Every Phase 4 deliverable (once scope and decisions `D-01..D-10` are approved) must pass five verification layers established during Phase 3:

1. **Offline & Fail-Closed Guard Tests:**
   - Validate all migration environment helpers and isolation wrappers refuse production/staging/unknown targets by default.
   - Zero regressions in `test_phase3_commercial_and_security.py`, `test_centralized_system_roles.py`, and `test_pg_fail_closed_and_isolation.py`.
2. **Real PostgreSQL Schema Isolation & Upgrade/Downgrade Verification:**
   - Every new Phase 4 Alembic revision MUST pass isolated `test_p3_<hex>` upgrade (`-> head`), clean downgrade round-trip, and zero-`public`-contamination checks on real PostgreSQL before touching shared Neon.
   - Verify exact live table count parity between SQLAlchemy `Base.metadata` and migrated PostgreSQL `pg_tables`.
3. **Database Least-Privilege, Trigger & Concurrency Testing (`revy_app_user` vs `revy_migration_owner`):**
   - Assert least-privilege grants for all new Phase 4 tables (append-only triggers on `billing_payments`, `billing_invoices`, stock ledgers, and 3-tier LIMS sign-off histories).
   - Multi-thread `threading.Barrier` concurrency tests for sequential statutory invoice numbering (`D-09`), inventory stock reservation/deduction (`D-07`), and sample barcode allocation (`D-03`).
4. **Backup / Restore Round-Trip & Runtime Startup Verification:**
   - Execute `pg_dump -Fc` -> clean DB `pg_restore` parity checks whenever triggers, `SECURITY DEFINER` routines, or new financial/LIMS schemas are added.
   - Verify `verify_alembic_schema()` passes as read-only non-owner `revy_app_user`.
5. **Frontend Build, Lint & Browser E2E Suite:**
   - Maintain `0` Oxlint errors and clean Vite build.
   - Execute automated headless browser UI verification for Phase 3 Commercial UI + new Phase 4 screens before sign-off.
