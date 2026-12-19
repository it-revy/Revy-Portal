import os
import logging
from urllib.parse import urlparse
from sqlalchemy import create_engine, event, pool
from sqlalchemy.orm import declarative_base, sessionmaker, Session
from app.core.config import settings

logger = logging.getLogger("revy.breakfast.db")

Base = declarative_base()


def _redact_db_url(url: str) -> str:
    try:
        parsed = urlparse(url)
        host = parsed.hostname or "local"
        db = parsed.path.lstrip("/") or ""
        return f"{parsed.scheme}://{host}/{db}"
    except Exception:
        return "<redacted>"


def get_engine():
    # CRITICAL P0 SAFETY GUARD: Test mode isolation to protect live databases
    if os.getenv("TESTING") == "1":
        backend_dir = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
        test_db_path = os.path.join(backend_dir, "test_isolated_suite.db").replace("\\", "/")
        test_url = os.getenv("TEST_DATABASE_URL", f"sqlite:///{test_db_path}")
        if test_url.startswith("postgres://"):
            test_url = test_url.replace("postgres://", "postgresql://", 1)
        logger.info(f"Connected to Isolated Test Database: {_redact_db_url(test_url)}")
        if test_url.startswith("postgresql"):
            return create_engine(test_url, poolclass=pool.NullPool, connect_args={})
        return create_engine(test_url, connect_args={"check_same_thread": False})

    db_url = settings.DATABASE_URL
    if db_url.startswith("postgres://"):
        db_url = db_url.replace("postgres://", "postgresql://", 1)
    connect_args = {}
    
    backend_dir = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    abs_sqlite_path = os.path.join(backend_dir, "breakfast.db").replace("\\", "/")
    fallback_url = f"sqlite:///{abs_sqlite_path}"
    
    # If using postgresql, handle pool settings
    if db_url.startswith("postgresql"):
        engine = create_engine(
            db_url,
            pool_size=10,
            max_overflow=20,
            pool_pre_ping=True,
            pool_recycle=300
        )
        logger.info(f"Configured PostgreSQL engine: {_redact_db_url(db_url)}")
        return engine
    elif db_url.startswith("sqlite"):
        connect_args = {"check_same_thread": False}

    engine = create_engine(db_url, connect_args=connect_args)
    return engine

engine = get_engine()
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine, expire_on_commit=False)

def get_db():
    db: Session = SessionLocal()
    try:
        yield db
    finally:
        db.close()

def init_db():
    """Create all tables in local SQLite test/dev database (never runs on PostgreSQL runtime)."""
    if engine.dialect.name == "postgresql":
        raise RuntimeError(
            "DDL PROHIBITED AT RUNTIME: init_db() / Base.metadata.create_all() "
            "cannot run against PostgreSQL. Run Alembic release migrations instead."
        )
    import app.models  # noqa: F401
    Base.metadata.create_all(bind=engine)


def _redact_engine_target(eng) -> str:
    """Return strictly {driver}://{host}/{database} from a SQLAlchemy Engine without credentials."""
    try:
        u = eng.url
        host = u.host or "local"
        db = u.database or ""
        return f"{u.drivername}://{host}/{db}"
    except Exception:
        return "<redacted>"


def _classify_schema_check_error(exc: Exception, eng, version_table: str, active_schema: str) -> RuntimeError:
    """Distinguish DNS, network, auth, SSL, and missing-migration-table errors without leaking secrets."""
    from sqlalchemy.exc import InterfaceError, OperationalError

    target = _redact_engine_target(eng)
    msg = str(exc).lower()

    if isinstance(exc, (OperationalError, InterfaceError)):
        if any(
            token in msg
            for token in (
                "could not translate host name",
                "name or service not known",
                "no such host is known",
                "nodename nor servname provided",
                "getaddrinfo failed",
            )
        ):
            return RuntimeError(
                f"Database DNS resolution failed for {target}: "
                "verify DATABASE_URL hostname (e.g. IPv4 pooler endpoint vs IPv6-only direct host) and DNS connectivity."
            )
        if any(
            token in msg
            for token in (
                "password authentication failed",
                "authentication failed",
                "no pg_hba.conf entry",
                "role ",
            )
        ):
            return RuntimeError(
                f"Database authentication failed for {target}: verify database username and password."
            )
        if any(token in msg for token in ("ssl", "tls", "certificate", "channel_binding")):
            return RuntimeError(
                f"Database SSL/TLS connection failed for {target}: verify sslmode and TLS configuration."
            )
        if any(
            token in msg
            for token in (
                "could not connect to server",
                "connection refused",
                "connection timed out",
                "timeout expired",
                "network is unreachable",
                "no route to host",
            )
        ):
            return RuntimeError(
                f"Database network connection failed for {target}: verify host, port, firewall, and database availability."
            )
        if "does not exist" in msg or "no such table" in msg:
            return RuntimeError(
                f"Schema migration required: {version_table} does not exist in schema '{active_schema}'. "
                "Run Alembic migrations before starting FastAPI."
            )
        return RuntimeError(f"Database connection failed for {target} ({type(exc).__name__}).")

    if "does not exist" in msg or "no such table" in msg or "undefinedtable" in type(exc).__name__.lower():
        return RuntimeError(
            f"Schema migration required: {version_table} does not exist in schema '{active_schema}'. "
            "Run Alembic migrations before starting FastAPI."
        )

    return RuntimeError(
        f"Schema migration required: unable to read {version_table} in schema '{active_schema}' ({type(exc).__name__})."
    )


def verify_alembic_schema(
    target_engine=None,
    script_location: str = None,
    target_schema: str = None,
    allow_multiple_heads: bool = True,
):
    """
    Read-only startup check verifying that live alembic_version revisions match
    all expected Alembic graph heads (supports single-head and multi-head graphs).
    Never executes DDL or migrations.
    """
    import re
    from alembic.config import Config
    from alembic.script import ScriptDirectory
    from sqlalchemy import text

    if target_schema is not None:
        clean_schema = str(target_schema).strip()
        if not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*", clean_schema):
            raise RuntimeError(f"Invalid target schema {target_schema!r}.")
        target_schema = clean_schema

    eng = target_engine or engine
    backend_dir = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    migrations_dir = script_location or os.path.join(backend_dir, "migrations")
    alembic_ini = os.path.join(backend_dir, "alembic.ini")

    cfg = Config(alembic_ini) if os.path.exists(alembic_ini) else Config()
    cfg.set_main_option("script_location", migrations_dir)
    script_dir = ScriptDirectory.from_config(cfg)
    expected_heads = set(script_dir.get_heads())
    if not expected_heads:
        raise RuntimeError("Alembic revision graph has no heads.")
    if not allow_multiple_heads and len(expected_heads) > 1:
        raise RuntimeError(
            f"Alembic revision graph has disconnected branches / multiple heads: {sorted(expected_heads)}."
        )

    known_revisions = {rev.revision for rev in script_dir.walk_revisions()}

    version_table = f'"{target_schema}".alembic_version' if (target_schema and eng.dialect.name == "postgresql") else "alembic_version"
    active_schema = target_schema or ("public" if eng.dialect.name == "postgresql" else "main")

    try:
        with eng.connect() as conn:
            if eng.dialect.name == "postgresql" and not target_schema:
                active_schema = conn.execute(text("SELECT pg_catalog.current_schema()")).scalar() or "public"
            rows = conn.execute(text(f"SELECT version_num FROM {version_table}")).fetchall()
    except Exception as exc:
        raise _classify_schema_check_error(exc, eng, version_table, active_schema) from exc

    live_revisions = {str(r[0]).strip() for r in rows if r and r[0]}
    if not live_revisions:
        raise RuntimeError(
            f"Schema migration required: {version_table} table is empty in schema '{active_schema}'. "
            "Run Alembic migrations before starting FastAPI."
        )

    unknown = live_revisions - known_revisions
    missing = expected_heads - live_revisions
    extra = live_revisions - expected_heads
    if missing or extra:
        details = []
        if unknown:
            details.append(f"unknown revision(s): {sorted(unknown)}")
        if missing:
            details.append(f"missing head(s): {sorted(missing)}")
        detail_suffix = f" ({'; '.join(details)})" if details else ""
        raise RuntimeError(
            f"Schema migration required: database revisions {sorted(live_revisions)} do not match "
            f"expected Alembic head(s) {sorted(expected_heads)} in schema '{active_schema}'{detail_suffix}."
        )

    return sorted(live_revisions)

