# Phase 3 — Database Role & Application Permission Matrix Verification

**Status Summary:**
- PostgreSQL 18.6 Role & Column Privilege Matrix (All `71/71` Migrated Tables): **`VERIFIED_POSTGRESQL`**
- FastAPI RBAC & Endpoint Permission Matrix (API Suite + PG Service Tests): **`VERIFIED_LOCAL`** / **`VERIFIED_POSTGRESQL`**
- Interactive Chrome DevTools Role Navigation E2E: **`NOT_VERIFIED`** (`DevToolsActivePort ENOENT`)
- Shared Neon Role Provisioning (`provision_db_roles.sql`): **`BLOCKED_SHARED_NEON`** (`REQUIRES_OWNER_APPROVAL`)

---

## 1. PostgreSQL Least-Privilege Roles (`revy_migration_owner` vs `revy_app_user`)

Verified on PG 18.6 (`TestStage5LeastPrivilegeMatrix` at head `f5a6b7c8d9e0`) with **`0` schema drift** (`71/71` live tables owned by `revy_migration_owner`, `0` objects owned by `revy_app_user`, `CREATE` revoked from `revy_app_user` and `PUBLIC`):

| Category | Expected `revy_app_user` ACL | Live Table Count | Verified Outcome | Status |
| :--- | :--- |---:| :--- | :--- |
| **A** | `SELECT` only | 6 (`alembic_version`, `departments`, `files`, `crm_proforma_*`) | `INSERT`/`UPDATE`/`DELETE` denied `42501` | **`VERIFIED_POSTGRESQL`** |
| **B** | `SELECT`, `INSERT` only | 5 (`audit_logs`, `crm_opportunity_stage_history`, `crm_service_price_history`, `crm_package_components`, `crm_package_addon_configurations`) | `UPDATE`/`DELETE` denied `42501` | **`VERIFIED_POSTGRESQL`** |
| **C** | Column-restricted `UPDATE` (`16` Draft columns) | 1 (`crm_opportunity_quotations`) | Protected lifecycle/tax/identity columns & `DELETE` denied `42501` | **`VERIFIED_POSTGRESQL`** |
| **D** | `SELECT`, `INSERT`, `DELETE` | 3 (`role_permissions`, `user_roles`, `module_role_permissions`) | `UPDATE` denied `42501` | **`VERIFIED_POSTGRESQL`** |
| **E** | `SELECT`, `INSERT`, `UPDATE` | **41** *(now includes `breakfast_temporary_requests` via `f5a6b7c8d9e0`)* | `DELETE` denied `42501` across all 41 tables | **`VERIFIED_POSTGRESQL`** |
| **F** | Full DML (`SELECT`, `INSERT`, `UPDATE`, `DELETE`) | 15 (`breakfast_*` [4], `crm_milestones`, `crm_opportunity_quotation_items`, `crm_service_*` [3], `crm_tax_rates`, `lead_*` [3], `public_holidays`, `user_module_memberships`) | 14/15 full DML ACL; `crm_opportunity_quotation_items` enforces non-Draft immutability trigger (`42501`) | **`VERIFIED_POSTGRESQL`** |
| **Total** | Complete Database | **`71` / `71` live tables** | Exact match with ORM (`70` ORM models + `alembic_version`) | **`VERIFIED_POSTGRESQL`** |

---

## 2. FastAPI RBAC Matrix

Verified in [test_phase3_commercial_and_security.py](file:///c:/Users/kavav/OneDrive/Desktop/REVY/Revy_Portal/backend/tests/test_phase3_commercial_and_security.py), [test_centralized_system_roles.py](file:///c:/Users/kavav/OneDrive/Desktop/REVY/Revy_Portal/backend/tests/test_centralized_system_roles.py), and `TestStage7And8AuditAndRuntimeSeparation`:

| Role | CRM Audit (`/crm/audit-logs`) | Breakfast Audit (`/audit-logs`) | Draft / Clone / Edit Quotation | Activate / Deactivate Quotation | View PI & HTML | Orphan PI Reconcile | Status |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| `CRM_ADMIN` | `200` (`CRM` only) | `403` without `breakfast.audit.view` | `200`/`201` | `200` | `200` | `200` | **`VERIFIED_LOCAL`** / **`VERIFIED_POSTGRESQL`** |
| `CRM_SALES_MANAGER` | `403` | `403` | `200`/`201` | `200` | `200` | `403` | **`VERIFIED_LOCAL`** / **`VERIFIED_POSTGRESQL`** |
| `CRM_SALES_EXECUTIVE` | `403` | `403` | `200`/`201` | `200` | `200` | `403` | **`VERIFIED_LOCAL`** / **`VERIFIED_POSTGRESQL`** |
| `CRM_SALES_COORDINATOR` | `403` | `403` | `200`/`201` | `200` | `200` | `403` | **`VERIFIED_LOCAL`** |
| `CRM_FINANCE_MANAGER` | `403` | `403` | `403` (Read-only) | `403` (Read-only) | `200` | `403` | **`VERIFIED_LOCAL`** / **`VERIFIED_POSTGRESQL`** |
| `IT_ADMIN` / `DIRECTOR` (non-CRM) | `403` | `200` (`CRM` excluded) | `403` | `403` | `403` | `403` | **`VERIFIED_LOCAL`** |
