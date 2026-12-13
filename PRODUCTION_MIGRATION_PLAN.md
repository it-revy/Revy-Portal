# REVY Portal – Production Migration Plan

## 1. Migration Graph

Production Baseline: `a4b5c6d7e8f9` (whose parent is `z3a4b5c6d7e8`).

```text
z3a4b5c6d7e8
├── a4b5c6d7e8f9 [CURRENT PRODUCTION]
│   └── b1c2d3e4f5a6 -> c2d3e4f5a6b7 -> d3e4f5a6b7c8 -> e4f5a6b7c8d9 -> f5a6b7c8d9e0
└── a2b3c4d5e6f7 -> b3c4d5e6f7a8 -> c4d5e6f7a8b9 -> d5e6f7a8b9c0
                                                                          │
                      MERGE HEAD: e6f7a8b9c0d1 ◄──────────────────────────┘
```

## 2. Exact Pending Migrations (10 Revisions Total)

| Order | Revision | Branch | Summary |
|---|---|---|---|
| 1–4 | `a2b3c4d5e6f7` -> `d5e6f7a8b9c0` | Branch A | Price Lists, Quotations, Opportunity Items (`Integer >= 1`), Currency `exchange_rate`, `currency_id` FK, `crm_opportunity_additional_contacts`, Business Area `WWT` normalization |
| 5–9 | `b1c2d3e4f5a6` -> `f5a6b7c8d9e0` | Branch B | Account structured addresses & hierarchy check, Audit classification & append-only trigger, Quotation lifecycle & snapshots, PI immutability + triggers + `SECURITY DEFINER` + 71-table `revy_app_user` matrix, `breakfast_temporary_requests` |
| 10 | `e6f7a8b9c0d1` | Merge | Merges `d5e6f7a8b9c0` + `f5a6b7c8d9e0`, enforces `USAGE`-only schema privileges, and grants `revy_app_user` least-privilege permissions on the 6 new Branch A tables (fails if any table is missing) |

Note: Migrations `a2b3c4d5e6f7`, `b3c4d5e6f7a8`, `d5e6f7a8b9c0`, and `f5a6b7c8d9e0` verify required columns/indexes if a target table already exists and raise a descriptive `RuntimeError` on partial/malformed schemas rather than silently skipping.

## 3. Prerequisites

1. Verified Supabase PostgreSQL backup taken immediately before maintenance window.
2. Staging PostgreSQL validation completed (`RUN_PG_INTEGRATION_TESTS=1`).
3. Backend application stopped or placed in maintenance mode during DDL + trigger installation.
4. `MIGRATION_DATABASE_URL` points to the **Direct** PostgreSQL endpoint as `revy_migration_owner` (not the pooler, not `revy_app_user`).
5. `ALLOW_PRODUCTION_MIGRATIONS="true"` and `ENVIRONMENT="production"` set **only** for the migration command in a clean PowerShell session.

## 4. Deployment Procedure (Windows PowerShell)

```powershell
cd backend

# 1. Verify current production revision (must be a4b5c6d7e8f9)
.\venv\Scripts\python.exe -m alembic current

# 2. Verify single target head (must be e6f7a8b9c0d1)
.\venv\Scripts\python.exe -m alembic heads

# 3. Execute upgrade to single merge head
$env:ENVIRONMENT = "production"
$env:ALLOW_PRODUCTION_MIGRATIONS = "true"
.\venv\Scripts\python.exe -m alembic upgrade head
Remove-Item Env:ALLOW_PRODUCTION_MIGRATIONS

# 4. Confirm post-migration revision
.\venv\Scripts\python.exe -m alembic current
```
