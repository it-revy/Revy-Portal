<#
.SYNOPSIS
    Windows PowerShell Alembic migration runner for REVY Portal.

.DESCRIPTION
    Validates Python, Alembic, required environment variables, database connectivity,
    current revision, expected single head, and backup confirmation before running
    backend/migrate.sh (via Git Bash when available, or Python/Alembic fallback).
    Never prints database passwords or connection secrets.

.EXITCODES
    0 - Migration succeeded (or database already at expected head)
    1 - Unexpected error
    2 - Python or Alembic not available
    3 - Required environment variables missing or invalid
    4 - Database connectivity check failed
    5 - Production backup confirmation missing or invalid backup file
    6 - Alembic migration graph invalid (zero or multiple heads)
    7 - Migration execution or post-migration verification failed
#>
[CmdletBinding()]
param(
    [string]$BackupFile = "",
    [switch]$ConfirmBackup,
    [switch]$DryRun,
    [switch]$SkipGitBash
)

$ErrorActionPreference = "Stop"

$ScriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$BackendDir = Split-Path -Parent $ScriptDir
Set-Location $BackendDir

function Get-RedactedUrl {
    param([string]$RawUrl)
    if ([string]::IsNullOrWhiteSpace($RawUrl)) { return "<missing>" }
    try {
        $uri = [System.Uri]$RawUrl.Trim()
        $db = $uri.AbsolutePath.TrimStart("/")
        if ([string]::IsNullOrWhiteSpace($db)) { $db = "<missing-db>" }
        return "$($uri.Scheme)://$($uri.Host)/$db"
    } catch {
        return "<unparseable>"
    }
}

function Find-PythonBin {
    $candidates = @(
        (Join-Path $BackendDir "venv\Scripts\python.exe"),
        (Join-Path (Split-Path -Parent $BackendDir) ".venv\Scripts\python.exe")
    )
    foreach ($c in $candidates) {
        if (Test-Path $c) { return $c }
    }
    $cmd = Get-Command "python" -ErrorAction SilentlyContinue
    if ($cmd) { return $cmd.Source }
    return $null
}

function Find-GitBash {
    $candidates = @(
        "C:\Program Files\Git\bin\bash.exe",
        "C:\Program Files (x86)\Git\bin\bash.exe"
    )
    foreach ($c in $candidates) {
        if (Test-Path $c) { return $c }
    }
    return $null
}

function Fail-WithCode {
    param([int]$Code, [string]$Message)
    [Console]::Error.WriteLine("ERROR: $Message")
    exit $Code
}

function Invoke-NativeQuiet {
    param([scriptblock]$Action)
    $prev = $ErrorActionPreference
    $ErrorActionPreference = "Continue"
    try {
        & $Action
    } finally {
        $ErrorActionPreference = $prev
    }
}

Write-Host "=== Step 1: Validate Python & Alembic ==="
$PythonBin = Find-PythonBin
if (-not $PythonBin) {
    Fail-WithCode 2 "Python interpreter not found in backend\venv, .venv, or PATH."
}

$alembicVer = Invoke-NativeQuiet { & $PythonBin -m alembic --version 2>&1 }
if ($LASTEXITCODE -ne 0) {
    Fail-WithCode 2 "Alembic is not available in Python environment ($PythonBin): $alembicVer"
}
Write-Host "Python:  $PythonBin"
Write-Host "Alembic: $alembicVer"

Write-Host "`n=== Step 2: Validate Environment Variables ==="
if ([string]::IsNullOrWhiteSpace($env:MIGRATION_DATABASE_URL)) {
    Fail-WithCode 3 "MIGRATION_DATABASE_URL is not set. Set it to revy_migration_owner credentials before running."
}

$envName = if ($env:ENVIRONMENT) { $env:ENVIRONMENT.Trim().ToLower() } else { "development" }
if ([string]::IsNullOrWhiteSpace($env:TARGET_SCHEMA)) {
    $env:TARGET_SCHEMA = "public"
}
if ($env:TARGET_SCHEMA -eq "public" -and [string]::IsNullOrWhiteSpace($env:ALLOW_PUBLIC_SCHEMA_MIGRATION)) {
    $env:ALLOW_PUBLIC_SCHEMA_MIGRATION = "true"
}

if (($envName -eq "production" -or $envName -eq "prod") -and ($env:ALLOW_PRODUCTION_MIGRATIONS -ne "true")) {
    Fail-WithCode 3 "ENVIRONMENT='$envName' requires ALLOW_PRODUCTION_MIGRATIONS='true'."
}

Write-Host "ENVIRONMENT:                   $envName"
Write-Host "TARGET_SCHEMA:                 $($env:TARGET_SCHEMA)"
Write-Host "ALLOW_PUBLIC_SCHEMA_MIGRATION: $($env:ALLOW_PUBLIC_SCHEMA_MIGRATION)"
Write-Host "MIGRATION_DATABASE_URL:        $(Get-RedactedUrl $env:MIGRATION_DATABASE_URL)"

Write-Host "`n=== Step 3: Validate Alembic Graph & Expected Head ==="
$expectedHead = & $PythonBin -c "
from alembic.config import Config
from alembic.script import ScriptDirectory
cfg = Config('alembic.ini')
heads = ScriptDirectory.from_config(cfg).get_heads()
if len(heads) != 1:
    raise SystemExit(f'Expected single Alembic head, found: {heads}')
print(heads[0])
"
if ($LASTEXITCODE -ne 0 -or [string]::IsNullOrWhiteSpace($expectedHead)) {
    Fail-WithCode 6 "Alembic migration graph validation failed: $expectedHead"
}
$expectedHead = $expectedHead.Trim()
Write-Host "Expected Alembic Head: $expectedHead"

Write-Host "`n=== Step 4: Validate Database Connection & Current Revision ==="
$dbCheckPy = @'
import os
from sqlalchemy import create_engine, pool, text
from migrations.env import validate_target_url, validate_target_schema

env_val = os.environ.get("ENVIRONMENT", "")
allow_prod = os.environ.get("ALLOW_PRODUCTION_MIGRATIONS", "").lower() == "true"
url, redacted = validate_target_url(
    os.environ.get("MIGRATION_DATABASE_URL"),
    env_val,
    allow_production=allow_prod,
)
allow_pub = os.environ.get("ALLOW_PUBLIC_SCHEMA_MIGRATION", "").lower() in ("true", "1", "yes")
target_schema = validate_target_schema(
    os.environ.get("TARGET_SCHEMA", "public"),
    allow_public=allow_pub,
    require_explicit=True,
)
eng = create_engine(url, poolclass=pool.NullPool)
try:
    with eng.connect() as conn:
        conn.execute(text("SELECT 1"))
        cur_schema = conn.execute(text("SELECT current_schema()")).scalar()
        print(f"DB_CONNECT_OK target={redacted} schema={cur_schema} target_schema={target_schema}")
finally:
    eng.dispose()
'@
$dbCheckOut = Invoke-NativeQuiet { $dbCheckPy | & $PythonBin - 2>&1 }
if ($LASTEXITCODE -ne 0) {
    Fail-WithCode 4 "Database connection validation failed: $dbCheckOut"
}
Write-Host $dbCheckOut

$currentOut = Invoke-NativeQuiet { & $PythonBin -m alembic current 2>&1 }
if ($LASTEXITCODE -ne 0) {
    Fail-WithCode 4 "Failed to read current Alembic revision: $currentOut"
}
Write-Host "Current Revision Output: $currentOut"

if ($currentOut -match [regex]::Escape($expectedHead)) {
    Write-Host "`nDatabase is already at expected Alembic head ($expectedHead). Nothing to migrate."
    exit 0
}

Write-Host "`n=== Step 5: Backup Confirmation ==="
if (-not [string]::IsNullOrWhiteSpace($BackupFile)) {
    if (-not (Test-Path $BackupFile)) {
        Fail-WithCode 5 "Backup file does not exist: $BackupFile"
    }
    $bInfo = Get-Item $BackupFile
    if ($bInfo.Length -le 0) {
        Fail-WithCode 5 "Backup file is empty (0 bytes): $BackupFile"
    }
    Write-Host "Verified backup file: $BackupFile ($($bInfo.Length) bytes)"
} elseif ($envName -eq "production" -or $envName -eq "prod") {
    if (-not $ConfirmBackup) {
        Fail-WithCode 5 "Production migration requires a verified backup. Pass -BackupFile <path> or -ConfirmBackup."
    }
    $reply = Read-Host "Confirm a recoverable production PostgreSQL backup exists before migrating (type YES to continue)"
    if ($reply -ne "YES") {
        Fail-WithCode 5 "Migration aborted: production backup was not confirmed."
    }
}

if ($DryRun) {
    Write-Host "`n=== DryRun Complete: All pre-flight checks passed. No migration executed. ==="
    exit 0
}

Write-Host "`n=== Step 6: Execute Migration ==="
$GitBash = if ($SkipGitBash) { $null } else { Find-GitBash }
if ($GitBash) {
    Write-Host "Executing backend/migrate.sh via Git Bash ($GitBash)..."
    $migrateShPath = (Join-Path $BackendDir "migrate.sh").Replace("\", "/")
    & $GitBash $migrateShPath
    if ($LASTEXITCODE -ne 0) {
        Fail-WithCode 7 "migrate.sh failed with exit code $LASTEXITCODE."
    }
} else {
    Write-Host "Git Bash not found/skipped; executing Alembic upgrade head via Python..."
    & $PythonBin -m alembic upgrade head
    if ($LASTEXITCODE -ne 0) {
        Fail-WithCode 7 "alembic upgrade head failed with exit code $LASTEXITCODE."
    }
}

Write-Host "`n=== Step 7: Verify Final Database Revision ==="
$finalOut = Invoke-NativeQuiet { & $PythonBin -m alembic current 2>&1 }
if ($LASTEXITCODE -ne 0) {
    Fail-WithCode 7 "Failed to verify final Alembic revision: $finalOut"
}
Write-Host "Final Revision Output: $finalOut"

if ($finalOut -notmatch [regex]::Escape($expectedHead)) {
    Fail-WithCode 7 "Post-migration verification failed! Expected head '$expectedHead', got: $finalOut"
}

Write-Host "`nSUCCESS: Database migrated and verified at head $expectedHead."
exit 0
