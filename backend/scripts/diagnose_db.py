"""Read-only database connectivity, schema, and Alembic diagnostic script.

Checks:
1. Configuration loading (redacted, zero secrets printed)
2. DNS resolution (IPv4 / IPv6)
3. PostgreSQL TCP connectivity
4. Authentication (SELECT 1)
5. Current PostgreSQL schema
6. Current Alembic revision vs expected head(s)

Never modifies the database or executes DDL/DML.
"""
import os
import socket
import sys
from pathlib import Path
from urllib.parse import urlparse

BACKEND_DIR = Path(__file__).resolve().parent.parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from sqlalchemy import text  # noqa: E402
from app.core.config import settings  # noqa: E402
from app.core.database import (  # noqa: E402
    _classify_schema_check_error,
    _redact_db_url,
    engine,
    verify_alembic_schema,
)


def main() -> int:
    print("=== 1. Configuration Loading ===")
    print(f"ENVIRONMENT: {settings.ENVIRONMENT}")
    print(f"DATABASE_URL: {_redact_db_url(settings.DATABASE_URL)}")
    if settings.MIGRATION_DATABASE_URL:
        print(f"MIGRATION_DATABASE_URL: {_redact_db_url(settings.MIGRATION_DATABASE_URL)}")
    else:
        print("MIGRATION_DATABASE_URL: <not set>")
    print(f"TARGET_SCHEMA: {settings.TARGET_SCHEMA!r}")
    print(f"ALLOW_PUBLIC_SCHEMA_MIGRATION: {settings.ALLOW_PUBLIC_SCHEMA_MIGRATION}")

    if engine.dialect.name != "postgresql":
        print(f"\nNon-PostgreSQL dialect detected ({engine.dialect.name}); skipping PG network checks.")
        return 0

    parsed = urlparse(settings.DATABASE_URL)
    host = parsed.hostname
    port = parsed.port or 5432

    print("\n=== 2. DNS Resolution ===")
    if not host:
        print("FAIL: Missing hostname in DATABASE_URL.")
        return 1
    try:
        addr_infos = socket.getaddrinfo(host, port, proto=socket.IPPROTO_TCP)
        families = sorted({f"{info[0].name}:{info[4][0]}" for info in addr_infos})
        print(f"PASS: Resolved {host}:{port} -> {', '.join(families)}")
    except socket.gaierror as exc:
        print(
            f"FAIL: DNS resolution failed for {host}:{port} ({exc}). "
            "If using Supabase direct host (db.<ref>.supabase.co), it is IPv6-only; "
            "use the IPv4-compatible Supabase Session Pooler endpoint on IPv4-only networks."
        )
        return 1

    print("\n=== 3. PostgreSQL TCP Connectivity ===")
    try:
        with socket.create_connection((host, port), timeout=5):
            print(f"PASS: TCP connection succeeded to {host}:{port}")
    except OSError as exc:
        print(f"FAIL: TCP connection failed to {host}:{port} ({exc}).")
        return 1

    print("\n=== 4. Authentication & 5. Current Schema ===")
    try:
        with engine.connect() as conn:
            conn.execute(text("SELECT 1"))
            print("PASS: Authentication and SELECT 1 succeeded.")
            cur_schema = conn.execute(text("SELECT pg_catalog.current_schema()")).scalar()
            print(f"PASS: Active current_schema() = {cur_schema!r}")
            if settings.TARGET_SCHEMA:
                exists = conn.execute(
                    text("SELECT 1 FROM information_schema.schemata WHERE schema_name = :s"),
                    {"s": settings.TARGET_SCHEMA},
                ).scalar()
                if not exists:
                    print(f"FAIL: Configured TARGET_SCHEMA {settings.TARGET_SCHEMA!r} does not exist.")
                    return 1
                print(f"PASS: Configured TARGET_SCHEMA {settings.TARGET_SCHEMA!r} exists.")
    except Exception as exc:
        classified = _classify_schema_check_error(
            exc,
            engine,
            f'"{settings.TARGET_SCHEMA}".alembic_version' if settings.TARGET_SCHEMA else "alembic_version",
            settings.TARGET_SCHEMA or "public",
        )
        print(f"FAIL: {classified}")
        return 1

    print("\n=== 6. Current Alembic Revision ===")
    try:
        revs = verify_alembic_schema(engine, target_schema=settings.TARGET_SCHEMA)
        print(f"PASS: Live Alembic revision(s) match expected head: {revs}")
    except Exception as exc:
        print(f"FAIL: {exc}")
        return 1

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
