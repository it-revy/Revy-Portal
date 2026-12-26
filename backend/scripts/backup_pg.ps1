<#
.SYNOPSIS
    PostgreSQL pg_dump backup and validation script for REVY Portal.

.DESCRIPTION
    Creates a PostgreSQL backup using pg_dump without overwriting existing backups,
    verifies file existence and non-zero size, and never prints connection secrets.

.EXITCODES
    0 - Backup created and verified
    2 - pg_dump executable not found
    3 - Database URL missing or invalid
    4 - Target backup file already exists (refusing to overwrite)
    5 - pg_dump execution failed
    6 - Backup file missing or zero bytes after pg_dump
#>
[CmdletBinding()]
param(
    [string]$DatabaseUrl = "",
    [string]$OutputDir = "",
    [string]$BackupFile = "",
    [ValidateSet("custom", "plain")]
    [string]$Format = "custom"
)

$ErrorActionPreference = "Stop"

$ScriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$BackendDir = Split-Path -Parent $ScriptDir

if ([string]::IsNullOrWhiteSpace($OutputDir)) {
    $OutputDir = Join-Path $BackendDir "data_backups"
}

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

function Find-PgDump {
    $cmd = Get-Command "pg_dump" -ErrorAction SilentlyContinue
    if ($cmd) { return $cmd.Source }

    $searchRoots = @(
        (Join-Path $env:LOCALAPPDATA "Programs\pgsql_client"),
        "C:\Program Files\PostgreSQL",
        "C:\Program Files (x86)\PostgreSQL"
    )
    foreach ($root in $searchRoots) {
        if (Test-Path $root) {
            $found = Get-ChildItem -Path $root -Filter "pg_dump.exe" -Recurse -ErrorAction SilentlyContinue |
                Sort-Object FullName -Descending |
                Select-Object -First 1
            if ($found) { return $found.FullName }
        }
    }
    return $null
}

function Fail-WithCode {
    param([int]$Code, [string]$Message)
    [Console]::Error.WriteLine("ERROR: $Message")
    exit $Code
}

$PgDumpBin = Find-PgDump
if (-not $PgDumpBin) {
    Fail-WithCode 2 "pg_dump not found in PATH or C:\Program Files\PostgreSQL. Install PostgreSQL client tools or use Supabase Dashboard backup."
}

if ([string]::IsNullOrWhiteSpace($DatabaseUrl)) {
    if (-not [string]::IsNullOrWhiteSpace($env:MIGRATION_DATABASE_URL)) {
        $DatabaseUrl = $env:MIGRATION_DATABASE_URL
    } elseif (-not [string]::IsNullOrWhiteSpace($env:DATABASE_URL)) {
        $DatabaseUrl = $env:DATABASE_URL
    }
}

if ([string]::IsNullOrWhiteSpace($DatabaseUrl)) {
    Fail-WithCode 3 "Database URL is required. Pass -DatabaseUrl or set MIGRATION_DATABASE_URL / DATABASE_URL."
}

$NormalizedUrl = $DatabaseUrl.Trim()
if ($NormalizedUrl.StartsWith("postgresql+psycopg2://")) {
    $NormalizedUrl = "postgresql://" + $NormalizedUrl.Substring("postgresql+psycopg2://".Length)
} elseif ($NormalizedUrl.StartsWith("postgres://")) {
    $NormalizedUrl = "postgresql://" + $NormalizedUrl.Substring("postgres://".Length)
}

if (-not $NormalizedUrl.StartsWith("postgresql://")) {
    Fail-WithCode 3 "Invalid PostgreSQL URL scheme for $(Get-RedactedUrl $NormalizedUrl)."
}

$Redacted = Get-RedactedUrl $NormalizedUrl
if (-not (Test-Path $OutputDir)) {
    New-Item -ItemType Directory -Path $OutputDir -Force | Out-Null
}

if ([string]::IsNullOrWhiteSpace($BackupFile)) {
    $ts = (Get-Date).ToUniversalTime().ToString("yyyyMMdd_HHmmss")
    $ext = if ($Format -eq "custom") { "dump" } else { "sql" }
    $BackupFile = Join-Path $OutputDir "pg_backup_${ts}.${ext}"
}

if (Test-Path $BackupFile) {
    Fail-WithCode 4 "Refusing to overwrite existing backup file: $BackupFile"
}

Write-Host "=== Creating PostgreSQL backup ==="
Write-Host "Target: $Redacted"
Write-Host "Output: $BackupFile"
Write-Host "Format: $Format"

$pgFormatFlag = if ($Format -eq "custom") { "-Fc" } else { "-Fp" }
$args = @(
    $pgFormatFlag,
    "--no-owner",
    "--no-privileges",
    "--file", $BackupFile,
    "--dbname", $NormalizedUrl
)

& $PgDumpBin @args
if ($LASTEXITCODE -ne 0) {
    if (Test-Path $BackupFile) {
        Remove-Item $BackupFile -Force -ErrorAction SilentlyContinue
    }
    Fail-WithCode 5 "pg_dump failed with exit code $LASTEXITCODE."
}

if (-not (Test-Path $BackupFile)) {
    Fail-WithCode 6 "Backup verification failed: file was not created at $BackupFile."
}

$fileInfo = Get-Item $BackupFile
if ($fileInfo.Length -le 0) {
    Fail-WithCode 6 "Backup verification failed: backup file is empty (0 bytes) at $BackupFile."
}

Write-Host "SUCCESS: Verified backup at $BackupFile ($($fileInfo.Length) bytes)."
exit 0
