import os
import re
import uuid
from dataclasses import dataclass
from typing import Optional, Tuple
from urllib.parse import urlparse

from sqlalchemy import create_engine, event, pool, text
from sqlalchemy.engine import Engine

ALLOWED_PG_TEST_HOSTS = frozenset({
    "ep-bold-mud-b5210bnt-pooler.c-7.us-east-2.aws.neon.tech",
    "ep-bold-mud-b5210bnt.c-7.us-east-2.aws.neon.tech",
})
ALLOWED_PG_TEST_DB = "neondb"
KNOWN_PROD_HOST_PATTERNS = ("ep-production", "prod-db", "revy-production")
EPHEMERAL_SCHEMA_RE = re.compile(r"^test_p3_[0-9a-f]{12}$")
FORBIDDEN_SCHEMAS = frozenset({"public", "pg_catalog", "information_schema"})


@dataclass(frozen=True)
class ActiveRunContext:
    schema_name: str
    created_oid: int
    created_owner: str


def redact_url(url: Optional[str]) -> str:
    """Strictly redact URLs to {scheme}://{host}/{dbname} with zero credentials."""
    if not url or not isinstance(url, str):
        return "<missing>"
    try:
        parsed = urlparse(url.strip())
        if not parsed.scheme:
            return "<unparseable>"
        host = parsed.hostname or "<missing-host>"
        db = parsed.path.lstrip("/") or "<missing-db>"
        return f"{parsed.scheme}://{host}/{db}"
    except Exception:
        return "<unparseable>"


def validate_pg_test_target(
    url: Optional[str],
    environment: Optional[str] = None,
) -> Tuple[str, str]:
    """
    Independent fail-closed PostgreSQL test target validator (FAIL-CLOSED-01).
    Does not trust unset ENVIRONMENT to allow unknown hosts.
    """
    env_val = (environment if environment is not None else os.environ.get("ENVIRONMENT", "")).strip().lower()
    if env_val in ("production", "staging", "prod", "stage"):
        raise RuntimeError(
            f"PG TEST TARGET GUARD: Blocked ENVIRONMENT={env_val!r} for target {redact_url(url)}."
        )

    if not url or not isinstance(url, str) or not url.strip():
        raise RuntimeError("PG TEST TARGET GUARD: Missing PostgreSQL test database URL.")

    norm = url.strip()
    if norm.startswith("postgres://"):
        norm = norm.replace("postgres://", "postgresql://", 1)

    try:
        parsed = urlparse(norm)
    except Exception as exc:
        raise RuntimeError(f"PG TEST TARGET GUARD: Malformed URL ({type(exc).__name__}).")

    scheme = (parsed.scheme or "").lower()
    if scheme not in ("postgresql", "postgresql+psycopg2"):
        raise RuntimeError(
            f"PG TEST TARGET GUARD: Non-PostgreSQL scheme {scheme!r} rejected ({redact_url(norm)})."
        )

    host = (parsed.hostname or "").lower()
    if not host:
        raise RuntimeError(f"PG TEST TARGET GUARD: Missing hostname ({redact_url(norm)}).")

    db_name = parsed.path.lstrip("/")
    if not db_name:
        raise RuntimeError(f"PG TEST TARGET GUARD: Missing database name ({redact_url(norm)}).")

    for pat in KNOWN_PROD_HOST_PATTERNS:
        if pat in host:
            raise RuntimeError(
                f"PG TEST TARGET GUARD: Host {redact_url(norm)} matches production pattern {pat!r}."
            )

    local_pg_allowed = (
        os.environ.get("ALLOW_LOCAL_PG_INTEGRATION", "").strip() == "1"
        and host in ("127.0.0.1", "localhost")
        and db_name in (ALLOWED_PG_TEST_DB, "revy_p3_test")
    )

    if not local_pg_allowed and (host not in ALLOWED_PG_TEST_HOSTS or db_name != ALLOWED_PG_TEST_DB):
        raise RuntimeError(
            f"PG TEST TARGET GUARD: Rejected non-allowlisted host/database {redact_url(norm)}."
        )

    return norm, redact_url(norm)


def validate_ephemeral_schema_name(schema_name: str) -> str:
    """Enforce strict test_p3_<12-hex> schema naming and forbid system schemas."""
    if not isinstance(schema_name, str):
        raise RuntimeError("ISOLATION GUARD: Schema name must be a string.")
    if (
        schema_name in FORBIDDEN_SCHEMAS
        or schema_name.startswith("pg_")
        or not EPHEMERAL_SCHEMA_RE.fullmatch(schema_name)
    ):
        raise RuntimeError(f"ISOLATION GUARD: Invalid ephemeral schema name {schema_name!r}.")
    return schema_name


def generate_ephemeral_schema_name() -> str:
    return validate_ephemeral_schema_name(f"test_p3_{uuid.uuid4().hex[:12]}")


def build_pg_isolated_engine(
    pg_url: str,
    schema_name: Optional[str] = None,
    environment: Optional[str] = None,
) -> Engine:
    """
    Create a dialect-safe PostgreSQL NullPool engine (never passing check_same_thread)
    with search_path locked strictly to schema_name (omitting public) when provided.
    Rejects Neon transaction-pooling (-pooler) endpoints when schema_name isolation is requested.
    """
    norm_url, redacted = validate_pg_test_target(pg_url, environment=environment)
    validated_schema = validate_ephemeral_schema_name(schema_name) if schema_name else None

    if validated_schema:
        host = (urlparse(norm_url).hostname or "").lower()
        if "-pooler." in host or host.endswith("-pooler"):
            raise RuntimeError(
                f"POOLING GUARD: Refusing session-level schema isolation on transaction-pooled host {redacted}. "
                "Use the direct non-pooler endpoint."
            )

    engine = create_engine(
        norm_url,
        poolclass=pool.NullPool,
        connect_args={},
    )

    if validated_schema:
        q_schema = '"' + validated_schema.replace('"', '""') + '"'

        @event.listens_for(engine, "connect")
        def _set_isolated_search_path(dbapi_connection, _connection_record):
            cur = dbapi_connection.cursor()
            try:
                cur.execute(f"SET search_path TO {q_schema}")
            finally:
                cur.close()

    return engine


def create_isolated_schema(conn, schema_name: str, expected_owner: Optional[str] = None) -> ActiveRunContext:
    """
    Create an isolated ephemeral schema WITHOUT IF NOT EXISTS and immediately capture
    its immutable PostgreSQL OID and owner role from pg_namespace.
    """
    valid = validate_ephemeral_schema_name(schema_name)
    q_schema = '"' + valid.replace('"', '""') + '"'

    ctx_row = conn.execute(text("SELECT current_database(), current_user")).fetchone()
    if ctx_row and isinstance(ctx_row[0], str) and ctx_row[0] != ALLOWED_PG_TEST_DB:
        raise RuntimeError(
            f"ISOLATION GUARD: Unexpected execution database {ctx_row[0]!r}; expected {ALLOWED_PG_TEST_DB!r}."
        )

    conn.execute(text(f"CREATE SCHEMA {q_schema}"))
    row = conn.execute(
        text(
            """
            SELECT n.oid, pg_get_userbyid(n.nspowner) AS owner_name, current_user AS cur_user
            FROM pg_namespace n
            WHERE n.nspname = :schema_name
            """
        ),
        {"schema_name": valid},
    ).fetchone()

    if not row:
        raise RuntimeError(f"ISOLATION GUARD: Newly created schema {valid!r} missing in pg_namespace.")

    created_oid, owner_name, cur_user = int(row[0]), str(row[1]), str(row[2])
    exp_owner = expected_owner or cur_user
    if owner_name != exp_owner:
        raise RuntimeError(
            f"ISOLATION GUARD: Schema {valid!r} owner mismatch (got {owner_name!r}, expected {exp_owner!r})."
        )

    conn.execute(text(f"SET search_path TO {q_schema}"))
    cur_schema = conn.execute(text("SELECT current_schema()")).scalar_one()
    if cur_schema != valid:
        raise RuntimeError(
            f"ISOLATION GUARD: current_schema() mismatch after SET search_path (got {cur_schema!r}, expected {valid!r})."
        )

    return ActiveRunContext(schema_name=valid, created_oid=created_oid, created_owner=owner_name)


def cleanup_isolated_schema(
    engine: Engine,
    ctx: ActiveRunContext,
    expected_schema_name: str,
    environment: Optional[str] = None,
) -> None:
    """
    Fail-closed cleanup: verifies execution context, disposes engine first, re-verifies
    schema name regex, system schema exclusion, pg_namespace OID, and pg_namespace owner
    under an explicit transaction lock BEFORE DROP SCHEMA.
    Aborts immediately without issuing DROP SCHEMA if any identity check fails.
    """
    engine.dispose()

    env_val = (environment if environment is not None else os.environ.get("ENVIRONMENT", "")).strip().lower()
    if env_val in ("production", "prod", "staging", "stage"):
        raise RuntimeError(f"CLEANUP ABORTED: Invalid execution context ENVIRONMENT={env_val!r}.")

    if not isinstance(ctx, ActiveRunContext):
        raise RuntimeError("CLEANUP ABORTED: Invalid ActiveRunContext.")
    if ctx.schema_name != expected_schema_name:
        raise RuntimeError(
            f"CLEANUP ABORTED: ActiveRunContext schema {ctx.schema_name!r} != expected {expected_schema_name!r}."
        )
    valid = validate_ephemeral_schema_name(ctx.schema_name)
    q_schema = '"' + valid.replace('"', '""') + '"'

    with engine.connect() as conn:
        ctx_row = conn.execute(text("SELECT current_database(), current_user")).fetchone()
        if ctx_row and isinstance(ctx_row[0], str):
            live_db, live_caller = ctx_row[0], str(ctx_row[1])
            if live_db != ALLOWED_PG_TEST_DB:
                raise RuntimeError(
                    f"CLEANUP ABORTED: Unexpected database {live_db!r}; expected {ALLOWED_PG_TEST_DB!r}."
                )
            if live_caller != ctx.created_owner:
                raise RuntimeError(
                    f"CLEANUP ABORTED: Caller {live_caller!r} != schema owner {ctx.created_owner!r}."
                )

        conn.execute(text("SELECT pg_advisory_xact_lock(hashtext(:schema_name))"), {"schema_name": valid})
        row = conn.execute(
            text(
                """
                SELECT n.oid, pg_get_userbyid(n.nspowner) AS owner_name
                FROM pg_namespace n
                WHERE n.nspname = :schema_name
                """
            ),
            {"schema_name": valid},
        ).fetchone()
        if not row:
            raise RuntimeError(f"CLEANUP ABORTED: Schema {valid!r} not found in pg_namespace.")

        live_oid, live_owner = int(row[0]), str(row[1])
        if live_oid != ctx.created_oid:
            raise RuntimeError(
                f"CLEANUP ABORTED: Schema {valid!r} OID mismatch (live={live_oid}, expected={ctx.created_oid})."
            )
        if live_owner != ctx.created_owner:
            raise RuntimeError(
                f"CLEANUP ABORTED: Schema {valid!r} owner mismatch (live={live_owner!r}, expected={ctx.created_owner!r})."
            )

        conn.execute(text(f"DROP SCHEMA {q_schema} CASCADE"))
        conn.commit()
