import os
import re
import sys
from logging.config import fileConfig
from typing import Optional, Tuple
from urllib.parse import urlparse

from alembic import context
from sqlalchemy import create_engine, pool, text

# Ensure backend root is in sys.path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from app.core.config import settings
from app.models import Base

target_metadata = Base.metadata

ALLOWED_NONPROD_HOSTS = frozenset({
    "ep-bold-mud-b5210bnt-pooler.c-7.us-east-2.aws.neon.tech",
    "ep-bold-mud-b5210bnt.c-7.us-east-2.aws.neon.tech",
})
ALLOWED_NONPROD_DB = "neondb"


def _get_allowed_nonprod_hosts() -> frozenset:
    """
    Return the effective set of approved non-production PostgreSQL hostnames.
    Combines built-in ALLOWED_NONPROD_HOSTS with optional exact hostnames from
    the ALLOWED_NONPROD_HOSTS env var / settings, rejecting wildcards or prod patterns.
    """
    hosts = set(ALLOWED_NONPROD_HOSTS)
    raw_extra = os.environ.get("ALLOWED_NONPROD_HOSTS")
    if raw_extra is None:
        raw_extra = getattr(settings, "ALLOWED_NONPROD_HOSTS", "") or ""
    for item in raw_extra.split(","):
        h = item.strip().lower()
        if not h:
            continue
        if any(ch in h for ch in ("*", "?", "/", "@", ":")):
            raise RuntimeError(
                f"TARGET ALLOWLIST GUARD TRIGGERED: Invalid or wildcard host {h!r} in ALLOWED_NONPROD_HOSTS."
            )
        for pattern in KNOWN_PRODUCTION_HOST_PATTERNS:
            if pattern in h:
                raise RuntimeError(
                    f"PRODUCTION SAFETY GUARD TRIGGERED: Host {h!r} in ALLOWED_NONPROD_HOSTS "
                    f"matches production pattern {pattern!r}."
                )
        hosts.add(h)
    return frozenset(hosts)
KNOWN_PRODUCTION_HOST_PATTERNS = (
    "ep-production",
    "prod-db",
    "revy-production",
)
ISOLATED_SCHEMA_PATTERN = re.compile(r"^test_p3_[0-9a-f]{12}$")


def redact_database_url(url: Optional[str]) -> str:
    """Return strictly {scheme}://{host}/{dbname} with zero credentials or tokens."""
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


def validate_target_url(
    url: Optional[str],
    environment: Optional[str] = None,
    *,
    allow_production: bool = False,
    staging_requested: bool = False,
) -> Tuple[str, str]:
    """
    Fail-closed PostgreSQL migration target validation.
    Rejects missing/malformed URLs, non-PostgreSQL schemes, unknown hosts,
    wrong database names, staging/production environments, and production hosts.
    Never relies solely on ENVIRONMENT being unset or 'development'.
    Returns (normalized_url, redacted_url).
    """
    env_val = (environment if environment is not None else os.environ.get("ENVIRONMENT", "")).strip().lower()
    redacted = redact_database_url(url)

    if env_val in ("production", "prod") and not allow_production:
        raise RuntimeError(
            f"PRODUCTION SAFETY GUARD TRIGGERED: Refusing migration under ENVIRONMENT={env_val!r} "
            f"for target {redacted}. Explicit ALLOW_PRODUCTION_MIGRATIONS='true' required."
        )

    if env_val in ("staging", "stage") and not staging_requested and not allow_production:
        raise RuntimeError(
            f"STAGING SAFETY GUARD TRIGGERED: Refusing default migration under ENVIRONMENT={env_val!r} "
            f"for target {redacted}."
        )

    if not url or not isinstance(url, str) or not url.strip():
        raise RuntimeError("TARGET GUARD TRIGGERED: Missing database URL.")

    normalized = url.strip()
    if normalized.startswith("postgres://"):
        normalized = normalized.replace("postgres://", "postgresql://", 1)

    try:
        parsed = urlparse(normalized)
    except Exception as exc:
        raise RuntimeError(f"TARGET GUARD TRIGGERED: Unparseable database URL ({type(exc).__name__}).")

    scheme = (parsed.scheme or "").lower()
    if scheme not in ("postgresql", "postgresql+psycopg2"):
        raise RuntimeError(
            f"TARGET GUARD TRIGGERED: Unsupported database scheme {scheme!r} for {redact_database_url(normalized)}."
        )

    host = (parsed.hostname or "").lower()
    if not host:
        raise RuntimeError(
            f"TARGET GUARD TRIGGERED: Missing hostname in target {redact_database_url(normalized)}."
        )

    db_name = parsed.path.lstrip("/")
    if not db_name:
        raise RuntimeError(
            f"TARGET GUARD TRIGGERED: Missing database name in target {redact_database_url(normalized)}."
        )

    for pattern in KNOWN_PRODUCTION_HOST_PATTERNS:
        if pattern in host:
            if staging_requested or not allow_production:
                raise RuntimeError(
                    f"PRODUCTION SAFETY GUARD TRIGGERED: Host {redact_database_url(normalized)} "
                    f"matches production pattern {pattern!r}."
                )

    local_pg_allowed = (
        os.environ.get("ALLOW_LOCAL_PG_INTEGRATION", "").strip() == "1"
        and host in ("127.0.0.1", "localhost")
        and db_name in (ALLOWED_NONPROD_DB, "revy_p3_test")
    )
    supabase_pooler_allowed = (
        host == "aws-0-ap-northeast-1.pooler.supabase.com"
        and db_name == "postgres"
        and (parsed.username or "").lower() == "postgres.vdwswboppiuqeffpudvk"
    )

    if not allow_production and not staging_requested and not local_pg_allowed and not supabase_pooler_allowed:
        allowed_hosts = _get_allowed_nonprod_hosts()
        if host not in allowed_hosts or db_name != ALLOWED_NONPROD_DB:
            raise RuntimeError(
                f"TARGET ALLOWLIST GUARD TRIGGERED: Rejected non-allowlisted target "
                f"{redact_database_url(normalized)}."
            )

    return normalized, redact_database_url(normalized)


def is_known_production_target(url: Optional[str]) -> bool:
    """Return True if URL or ENVIRONMENT indicates a production target."""
    if os.environ.get("ENVIRONMENT", "").strip().lower() in ("production", "prod"):
        return True
    if not url or not isinstance(url, str):
        return False
    try:
        host = (urlparse(url.strip()).hostname or "").lower()
        return any(pat in host for pat in KNOWN_PRODUCTION_HOST_PATTERNS)
    except Exception:
        return False


def validate_target_schema(
    schema_name: Optional[str],
    *,
    allow_public: bool = False,
    require_explicit: bool = False,
) -> Optional[str]:
    """
    Allow only strict ephemeral test_p3_<12-hex>, or 'public' when allow_public=True.
    When require_explicit=True, rejects None so migrations cannot silently fall back to public.
    """
    if schema_name is None or (isinstance(schema_name, str) and not schema_name.strip()):
        if require_explicit:
            raise RuntimeError(
                "ISOLATION GUARD TRIGGERED: Explicit target_schema is required; "
                "refusing silent fallback to 'public'. Set TARGET_SCHEMA (or pass -x target_schema=<schema>); "
                "for 'public', also set ALLOW_PUBLIC_SCHEMA_MIGRATION='true'."
            )
        return None
    s = schema_name.strip()
    if s == "public":
        if allow_public:
            return s
        raise RuntimeError(
            "ISOLATION GUARD TRIGGERED: 'public' schema migration requires explicit "
            "ALLOW_PUBLIC_SCHEMA_MIGRATION='true'."
        )
    if ISOLATED_SCHEMA_PATTERN.fullmatch(s):
        return s
    raise RuntimeError(f"ISOLATION GUARD TRIGGERED: Invalid target_schema {schema_name!r}.")


def resolve_target_schema(cfg=None, x_args: Optional[dict] = None) -> str:
    """
    Resolve and validate explicit target_schema from Alembic attributes, -x args,
    TARGET_SCHEMA env var, or centralized settings, without silent fallback to 'public'.
    """
    x_args = x_args or {}
    env_allow = os.environ.get("ALLOW_PUBLIC_SCHEMA_MIGRATION", "").strip().lower()
    if env_allow in ("true", "1", "yes"):
        allow_public = True
    elif env_allow in ("false", "0", "no"):
        allow_public = False
    else:
        allow_public = bool(getattr(settings, "ALLOW_PUBLIC_SCHEMA_MIGRATION", False))

    raw_schema = (
        (cfg.attributes.get("target_schema") if cfg is not None else None)
        or x_args.get("target_schema")
        or os.environ.get("TARGET_SCHEMA")
        or getattr(settings, "TARGET_SCHEMA", None)
    )
    if isinstance(raw_schema, str) and not raw_schema.strip():
        raw_schema = None
    if raw_schema is None and allow_public:
        raw_schema = "public"
    validated = validate_target_schema(
        raw_schema,
        allow_public=allow_public,
        require_explicit=True,
    )
    assert validated is not None
    return validated


def _reject_pooler_for_isolated_schema(url: str, target_schema: Optional[str]) -> None:
    """Neon -pooler uses transaction pooling where session-level SET search_path is unsafe."""
    if not target_schema or target_schema == "public":
        return
    host = (urlparse(url).hostname or "").lower()
    if "-pooler." in host or host.endswith("-pooler"):
        raise RuntimeError(
            f"POOLING GUARD TRIGGERED: Host {redact_database_url(url)} uses transaction pooling (-pooler), "
            f"which is unsafe for isolated schema {target_schema!r}. Use the direct non-pooler endpoint."
        )


def get_url() -> str:
    x_args = context.get_x_argument(as_dictionary=True)
    staging_requested = (
        x_args.get("staging", "").lower() in ("true", "1", "yes")
        or x_args.get("env", "").lower() == "staging"
        or os.environ.get("EXECUTE_STAGING_MIGRATION", "").lower() in ("true", "1")
    )
    allow_prod = os.environ.get("ALLOW_PRODUCTION_MIGRATIONS", "").lower() == "true"

    if "sqlalchemy.url" in x_args:
        raw_url = x_args["sqlalchemy.url"]
    elif staging_requested:
        raw_url = os.environ.get("STAGING_DATABASE_URL")
        if not raw_url:
            raise RuntimeError(
                "STAGING MIGRATION GUARD: Staging migration explicitly requested, "
                "but STAGING_DATABASE_URL is not configured."
            )
    else:
        raw_url = (
            os.environ.get("MIGRATION_DATABASE_URL")
            or getattr(settings, "MIGRATION_DATABASE_URL", None)
            or os.environ.get("DATABASE_URL")
            or settings.DATABASE_URL
        )

    normalized_url, _ = validate_target_url(
        raw_url,
        os.environ.get("ENVIRONMENT"),
        allow_production=allow_prod,
        staging_requested=staging_requested,
    )
    return normalized_url


def run_migrations_offline() -> None:
    cfg = context.config
    x_args = context.get_x_argument(as_dictionary=True)
    target_schema = resolve_target_schema(cfg, x_args)
    url = get_url()
    configure_kwargs = {
        "url": url,
        "target_metadata": target_metadata,
        "literal_binds": True,
        "dialect_opts": {"paramstyle": "named"},
    }
    if target_schema and target_schema != "public":
        configure_kwargs["version_table_schema"] = target_schema
        configure_kwargs["include_schemas"] = False
    context.configure(**configure_kwargs)
    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    cfg = context.config
    x_args = context.get_x_argument(as_dictionary=True)
    target_schema = resolve_target_schema(cfg, x_args)
    injected_connection = cfg.attributes.get("connection")

    if injected_connection is not None:
        configure_kwargs = {
            "connection": injected_connection,
            "target_metadata": target_metadata,
        }
        if target_schema and target_schema != "public":
            cur_schema = injected_connection.execute(text("SELECT current_schema()")).scalar_one()
            if cur_schema != target_schema:
                raise RuntimeError(
                    f"ISOLATION GUARD TRIGGERED: Expected current_schema()={target_schema!r}, got {cur_schema!r}."
                )
            configure_kwargs["version_table_schema"] = target_schema
            configure_kwargs["include_schemas"] = False

        context.configure(**configure_kwargs)
        with context.begin_transaction():
            if target_schema and target_schema != "public":
                q_schema = '"' + target_schema.replace('"', '""') + '"'
                injected_connection.execute(text(f"SET LOCAL search_path TO {q_schema}"))
            context.run_migrations()
        return

    url = get_url()
    _reject_pooler_for_isolated_schema(url, target_schema)
    connectable = create_engine(url, poolclass=pool.NullPool, connect_args={})
    try:
        with connectable.connect() as connection:
            configure_kwargs = {
                "connection": connection,
                "target_metadata": target_metadata,
            }
            if target_schema and target_schema != "public":
                q_schema = '"' + target_schema.replace('"', '""') + '"'
                connection.execute(text(f"SET search_path TO {q_schema}"))
                cur_schema = connection.execute(text("SELECT current_schema()")).scalar_one()
                if cur_schema != target_schema:
                    raise RuntimeError(
                        f"ISOLATION GUARD TRIGGERED: Expected current_schema()={target_schema!r}, got {cur_schema!r}."
                    )
                if connection.in_transaction():
                    connection.commit()
                configure_kwargs["version_table_schema"] = target_schema
                configure_kwargs["include_schemas"] = False

            context.configure(**configure_kwargs)
            with context.begin_transaction():
                if target_schema and target_schema != "public":
                    q_schema = '"' + target_schema.replace('"', '""') + '"'
                    connection.execute(text(f"SET LOCAL search_path TO {q_schema}"))
                context.run_migrations()
    finally:
        connectable.dispose()


def _in_alembic_runtime() -> bool:
    try:
        _ = context.config
        return True
    except Exception:
        return False


if _in_alembic_runtime():
    if context.config.config_file_name is not None:
        fileConfig(context.config.config_file_name)
    if context.is_offline_mode():
        run_migrations_offline()
    else:
        run_migrations_online()
