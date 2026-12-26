import os
import re
import sys
from pathlib import Path
from unittest.mock import MagicMock

import pytest
from sqlalchemy import pool

BACKEND_DIR = Path(__file__).resolve().parent.parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from migrations import env as alembic_env  # noqa: E402
from tests import pg_isolation_helper as pg_helper  # noqa: E402

SENTINEL_USER = "FAKE_USER_SENTINEL"
SENTINEL_PASS = "FAKE_PASS_XYZ_987"
SENTINEL_TOKEN = "SECRET_KEY=TOK"


def _assert_no_secret_leak(msg: str) -> None:
    for secret in (SENTINEL_USER, SENTINEL_PASS, SENTINEL_TOKEN):
        assert secret not in msg, f"Credential sentinel leaked in message: {msg}"


class TestOfflineFailClosedValidation:
    """FAIL-CLOSED-01: Independent 10-case offline target validation (0 DB connections)."""

    @pytest.mark.parametrize(
        "case_name,url,env_val",
        [
            (
                "production_env",
                f"postgresql://{SENTINEL_USER}:{SENTINEL_PASS}@ep-bold-mud-b5210bnt-pooler.c-7.us-east-2.aws.neon.tech/neondb?{SENTINEL_TOKEN}",
                "production",
            ),
            (
                "staging_env",
                f"postgresql://{SENTINEL_USER}:{SENTINEL_PASS}@ep-bold-mud-b5210bnt-pooler.c-7.us-east-2.aws.neon.tech/neondb?{SENTINEL_TOKEN}",
                "staging",
            ),
            (
                "unset_env_unknown_host",
                f"postgresql://{SENTINEL_USER}:{SENTINEL_PASS}@unknown-cluster.example.com/neondb?{SENTINEL_TOKEN}",
                "",
            ),
            (
                "stale_silent_sound_host",
                f"postgresql://{SENTINEL_USER}:{SENTINEL_PASS}@ep-silent-sound-b49uucbd-pooler.c-6.us-east-2.aws.neon.tech/neondb?{SENTINEL_TOKEN}",
                "development",
            ),
            (
                "wrong_db_name",
                f"postgresql://{SENTINEL_USER}:{SENTINEL_PASS}@ep-bold-mud-b5210bnt-pooler.c-7.us-east-2.aws.neon.tech/prod_db?{SENTINEL_TOKEN}",
                "development",
            ),
            (
                "wrong_scheme_sqlite",
                "sqlite:///./test_isolated_suite.db",
                "development",
            ),
            (
                "missing_url",
                None,
                "development",
            ),
            (
                "malformed_url_no_scheme",
                f"://bad@{SENTINEL_PASS}",
                "development",
            ),
            (
                "missing_hostname",
                f"postgresql://{SENTINEL_USER}:{SENTINEL_PASS}@/neondb?{SENTINEL_TOKEN}",
                "development",
            ),
            (
                "prod_host_pattern",
                f"postgresql://{SENTINEL_USER}:{SENTINEL_PASS}@ep-production-cluster.us-east-2.aws.neon.tech/neondb?{SENTINEL_TOKEN}",
                "development",
            ),
        ],
    )
    def test_dual_guards_reject_unsafe_targets_and_redact_secrets(self, case_name, url, env_val):
        with pytest.raises(RuntimeError) as exc_env:
            alembic_env.validate_target_url(url, environment=env_val)
        _assert_no_secret_leak(str(exc_env.value))

        with pytest.raises(RuntimeError) as exc_helper:
            pg_helper.validate_pg_test_target(url, environment=env_val)
        _assert_no_secret_leak(str(exc_helper.value))

    @pytest.mark.parametrize(
        "host",
        [
            "ep-bold-mud-b5210bnt-pooler.c-7.us-east-2.aws.neon.tech",
            "ep-bold-mud-b5210bnt.c-7.us-east-2.aws.neon.tech",
        ],
    )
    def test_allowlisted_nonprod_targets_accept_and_redact(self, host):
        raw_url = f"postgres://{SENTINEL_USER}:{SENTINEL_PASS}@{host}/neondb?sslmode=require&{SENTINEL_TOKEN}"

        norm_env, red_env = alembic_env.validate_target_url(raw_url, environment="development")
        norm_hlp, red_hlp = pg_helper.validate_pg_test_target(raw_url, environment="development")

        assert norm_env.startswith("postgresql://")
        assert norm_hlp.startswith("postgresql://")
        assert red_env == f"postgresql://{host}/neondb"
        assert red_hlp == f"postgresql://{host}/neondb"
        _assert_no_secret_leak(red_env)
        _assert_no_secret_leak(red_hlp)

    def test_stale_silent_sound_removed_from_env_py(self):
        env_src = (BACKEND_DIR / "migrations" / "env.py").read_text(encoding="utf-8")
        assert "ep-silent-sound" not in env_src
        assert "ep-bold-mud-b5210bnt" in env_src


class TestOfflineDialectAndSchemaIsolationGuards:
    """Offline checks for NullPool / no check_same_thread / strict schema regex & cleanup aborts."""

    def test_dialect_safe_pg_engine_omits_sqlite_check_same_thread(self):
        schema = pg_helper.generate_ephemeral_schema_name()
        assert re.fullmatch(r"^test_p3_[0-9a-f]{12}$", schema)

        url = f"postgres://{SENTINEL_USER}:{SENTINEL_PASS}@ep-bold-mud-b5210bnt.c-7.us-east-2.aws.neon.tech/neondb"
        eng = pg_helper.build_pg_isolated_engine(url, schema_name=schema, environment="development")
        try:
            assert eng.dialect.name == "postgresql"
            assert isinstance(eng.pool, pool.NullPool)
        finally:
            eng.dispose()

    @pytest.mark.parametrize(
        "bad_schema",
        [
            "public",
            "pg_catalog",
            "information_schema",
            "pg_temp_1",
            "test_p3_short",
            "test_p3_ZZZZZZZZZZZZ",
            'test_p3_abcdef123456"; DROP SCHEMA public; --',
        ],
    )
    def test_rejects_system_and_invalid_schema_names(self, bad_schema):
        with pytest.raises(RuntimeError):
            pg_helper.validate_ephemeral_schema_name(bad_schema)
        with pytest.raises(RuntimeError):
            alembic_env.validate_target_schema(bad_schema)

    def test_cleanup_aborts_without_drop_when_oid_tampered(self):
        ctx = pg_helper.ActiveRunContext(
            schema_name="test_p3_0123456789ab",
            created_oid=11111,
            created_owner="neondb_owner",
        )
        fake_conn = MagicMock()
        fake_conn.execute.return_value.fetchone.return_value = (99999, "neondb_owner")
        fake_engine = MagicMock()
        fake_engine.connect.return_value.__enter__.return_value = fake_conn

        with pytest.raises(RuntimeError, match="OID mismatch"):
            pg_helper.cleanup_isolated_schema(fake_engine, ctx, "test_p3_0123456789ab")

        fake_engine.dispose.assert_called_once()
        executed_sql = " ".join(str(c.args[0]) for c in fake_conn.execute.call_args_list)
        assert "DROP SCHEMA" not in executed_sql

    def test_cleanup_aborts_without_drop_when_owner_tampered(self):
        ctx = pg_helper.ActiveRunContext(
            schema_name="test_p3_0123456789ab",
            created_oid=11111,
            created_owner="neondb_owner",
        )
        fake_conn = MagicMock()
        fake_conn.execute.return_value.fetchone.return_value = (11111, "rogue_owner")
        fake_engine = MagicMock()
        fake_engine.connect.return_value.__enter__.return_value = fake_conn

        with pytest.raises(RuntimeError, match="owner mismatch"):
            pg_helper.cleanup_isolated_schema(fake_engine, ctx, "test_p3_0123456789ab")

        executed_sql = " ".join(str(c.args[0]) for c in fake_conn.execute.call_args_list)
        assert "DROP SCHEMA" not in executed_sql

    def test_cleanup_aborts_without_drop_on_schema_name_mismatch_or_public(self):
        ctx = pg_helper.ActiveRunContext(
            schema_name="public",
            created_oid=2200,
            created_owner="neondb_owner",
        )
        fake_engine = MagicMock()

        with pytest.raises(RuntimeError):
            pg_helper.cleanup_isolated_schema(fake_engine, ctx, "public")
        fake_engine.connect.assert_not_called()

        ctx2 = pg_helper.ActiveRunContext(
            schema_name="test_p3_0123456789ab",
            created_oid=11111,
            created_owner="neondb_owner",
        )
        with pytest.raises(RuntimeError, match="!= expected"):
            pg_helper.cleanup_isolated_schema(fake_engine, ctx2, "test_p3_fedcba987654")
        fake_engine.connect.assert_not_called()

    def test_existing_migrations_contain_no_hardcoded_public_prefix(self):
        versions_dir = BACKEND_DIR / "migrations" / "versions"
        for py_file in sorted(versions_dir.glob("*.py")):
            src = py_file.read_text(encoding="utf-8")
            assert not re.search(r"\bpublic\.", src), f"Hardcoded public. in {py_file.name}"

    def test_env_refuses_silent_fallback_to_public_and_pooler_isolation(self):
        with pytest.raises(RuntimeError, match="Explicit target_schema is required"):
            alembic_env.validate_target_schema(None, allow_public=False, require_explicit=True)

        with pytest.raises(RuntimeError, match="ALLOW_PUBLIC_SCHEMA_MIGRATION"):
            alembic_env.validate_target_schema("public", allow_public=False, require_explicit=True)

        assert alembic_env.validate_target_schema("public", allow_public=True, require_explicit=True) == "public"

        pooler_url = f"postgresql://{SENTINEL_USER}:{SENTINEL_PASS}@ep-bold-mud-b5210bnt-pooler.c-7.us-east-2.aws.neon.tech/neondb"
        with pytest.raises(RuntimeError, match="POOLING GUARD") as exc_env:
            alembic_env._reject_pooler_for_isolated_schema(pooler_url, "test_p3_0123456789ab")
        _assert_no_secret_leak(str(exc_env.value))

        with pytest.raises(RuntimeError, match="POOLING GUARD") as exc_hlp:
            pg_helper.build_pg_isolated_engine(pooler_url, schema_name="test_p3_0123456789ab", environment="development")
        _assert_no_secret_leak(str(exc_hlp.value))

    def test_resolve_target_schema_from_env_without_silent_public_fallback(self, monkeypatch):
        monkeypatch.delenv("TARGET_SCHEMA", raising=False)
        monkeypatch.delenv("ALLOW_PUBLIC_SCHEMA_MIGRATION", raising=False)
        monkeypatch.setattr(alembic_env.settings, "TARGET_SCHEMA", None)
        monkeypatch.setattr(alembic_env.settings, "ALLOW_PUBLIC_SCHEMA_MIGRATION", False)

        with pytest.raises(RuntimeError, match="Explicit target_schema is required"):
            alembic_env.resolve_target_schema()

        monkeypatch.setenv("TARGET_SCHEMA", "public")
        with pytest.raises(RuntimeError, match="ALLOW_PUBLIC_SCHEMA_MIGRATION"):
            alembic_env.resolve_target_schema()

        monkeypatch.setenv("ALLOW_PUBLIC_SCHEMA_MIGRATION", "true")
        assert alembic_env.resolve_target_schema() == "public"

        monkeypatch.setenv("TARGET_SCHEMA", "test_p3_0123456789ab")
        monkeypatch.delenv("ALLOW_PUBLIC_SCHEMA_MIGRATION", raising=False)
        assert alembic_env.resolve_target_schema() == "test_p3_0123456789ab"

    def test_cleanup_aborts_on_invalid_execution_context(self):
        ctx = pg_helper.ActiveRunContext(
            schema_name="test_p3_0123456789ab",
            created_oid=11111,
            created_owner="neondb_owner",
        )
        fake_engine = MagicMock()
        with pytest.raises(RuntimeError, match="Invalid execution context"):
            pg_helper.cleanup_isolated_schema(fake_engine, ctx, "test_p3_0123456789ab", environment="production")
        fake_engine.connect.assert_not_called()

        # Wrong live database in execution context
        fake_conn = MagicMock()
        fake_conn.execute.side_effect = [
            MagicMock(fetchone=MagicMock(return_value=("other_prod_db", "neondb_owner"))),
        ]
        fake_engine2 = MagicMock()
        fake_engine2.connect.return_value.__enter__.return_value = fake_conn
        with pytest.raises(RuntimeError, match="Unexpected database"):
            pg_helper.cleanup_isolated_schema(fake_engine2, ctx, "test_p3_0123456789ab", environment="development")
        executed_sql = " ".join(str(c.args[0]) for c in fake_conn.execute.call_args_list)
        assert "DROP SCHEMA" not in executed_sql

    def test_database_py_get_engine_dialect_safe_and_redacted(self, monkeypatch):
        from app.core import database as core_db

        monkeypatch.setenv("TESTING", "1")
        monkeypatch.setenv(
            "TEST_DATABASE_URL",
            f"postgres://{SENTINEL_USER}:{SENTINEL_PASS}@ep-bold-mud-b5210bnt.c-7.us-east-2.aws.neon.tech/neondb",
        )
        eng = core_db.get_engine()
        try:
            assert eng.dialect.name == "postgresql"
            assert isinstance(eng.pool, pool.NullPool)
        finally:
            eng.dispose()

        red = core_db._redact_db_url(
            f"postgresql://{SENTINEL_USER}:{SENTINEL_PASS}@ep-bold-mud-b5210bnt.c-7.us-east-2.aws.neon.tech/neondb?{SENTINEL_TOKEN}"
        )
        _assert_no_secret_leak(red)
        assert red == "postgresql://ep-bold-mud-b5210bnt.c-7.us-east-2.aws.neon.tech/neondb"


@pytest.mark.skipif(
    os.environ.get("RUN_PG_INTEGRATION_TESTS") != "1",
    reason="Real PostgreSQL integration tests require explicit RUN_PG_INTEGRATION_TESTS=1 authorization.",
)
class TestAuthorizedPostgresIsolationIntegration:
    """Real PostgreSQL isolated-schema integration tests (executed only when explicitly authorized)."""

    def test_isolated_schema_alembic_lifecycle_and_cleanup(self):
        from alembic import command
        from alembic.config import Config
        from sqlalchemy import text

        raw_url = os.environ.get("PG_TEST_DIRECT_URL") or os.environ.get("DATABASE_URL")
        schema = pg_helper.generate_ephemeral_schema_name()
        eng = pg_helper.build_pg_isolated_engine(raw_url, schema_name=schema, environment=os.environ.get("ENVIRONMENT", "development"))
        ctx = None
        try:
            with eng.begin() as conn:
                ctx = pg_helper.create_isolated_schema(conn, schema)
            cfg = Config(str(BACKEND_DIR / "alembic.ini"))
            cfg.set_main_option("script_location", str(BACKEND_DIR / "migrations"))
            cfg.attributes["target_schema"] = schema
            command.upgrade(cfg, "head")
            with eng.connect() as conn:
                ver_in_schema = conn.execute(
                    text(f'SELECT version_num FROM "{schema}".alembic_version')
                ).scalar_one()
                assert ver_in_schema == "f5a6b7c8d9e0"
            command.downgrade(cfg, "a4b5c6d7e8f9")
        finally:
            if ctx is not None:
                pg_helper.cleanup_isolated_schema(eng, ctx, schema, environment=os.environ.get("ENVIRONMENT", "development"))
            else:
                eng.dispose()
