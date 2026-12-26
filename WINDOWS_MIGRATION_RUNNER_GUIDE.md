# REVY Portal – Windows Migration Runner Guide

## 1. Overview

Two PowerShell 5.1+ scripts in `backend/scripts/` provide safe, repeatable database backup and Alembic migration execution on Windows 11:

- [backend/scripts/backup_pg.ps1](file:///c:/Users/kavav/OneDrive/Desktop/REVY/Revy_Portal/backend/scripts/backup_pg.ps1) — Creates and verifies a `pg_dump` backup without overwriting existing files.
- [backend/scripts/run_migration.ps1](file:///c:/Users/kavav/OneDrive/Desktop/REVY/Revy_Portal/backend/scripts/run_migration.ps1) — Runs pre-flight checks, executes `backend/migrate.sh` via Git Bash (or Python fallback), and verifies the final Alembic head.

Neither script ever prints database passwords, tokens, or full connection strings.

## 2. `run_migration.ps1` Parameters

| Parameter | Description |
|---|---|
| `-BackupFile <path>` | Path to a verified backup file (checks existence and size > 0 bytes). |
| `-ConfirmBackup` | Prompts for explicit `YES` confirmation when migrating in `production`/`prod` without `-BackupFile`. |
| `-DryRun` | Runs all pre-flight checks (Python, Alembic, env vars, DB connection, current rev, expected head, backup check) without executing `upgrade head`. |
| `-SkipGitBash` | Forces direct Python execution (`python -m alembic upgrade head`) instead of Git Bash `migrate.sh`. |

## 3. Exit Codes

### `run_migration.ps1`
| Code | Meaning |
|---|---|
| `0` | Migration succeeded or database already at expected head |
| `2` | Python or Alembic not found |
| `3` | Required environment variables missing or invalid |
| `4` | Database connectivity or `alembic current` check failed |
| `5` | Production backup confirmation missing or invalid backup file |
| `6` | Alembic graph invalid (zero or multiple heads) |
| `7` | Migration execution or post-migration head verification failed |

### `backup_pg.ps1`
| Code | Meaning |
|---|---|
| `0` | Backup created and verified (non-zero size) |
| `2` | `pg_dump` executable not found |
| `3` | Database URL missing or invalid |
| `4` | Target backup file already exists (refuses to overwrite) |
| `5` | `pg_dump` failed |
| `6` | Output file missing or 0 bytes |
