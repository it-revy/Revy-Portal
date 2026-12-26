import os
import tempfile
import pytest
from alembic.config import Config
from alembic.script import ScriptDirectory
from sqlalchemy import create_engine

from app.core.database import verify_alembic_schema


BACKEND_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
MIGRATIONS_DIR = os.path.join(BACKEND_DIR, "migrations")


def _make_sqlite_with_versions(versions):
    eng = create_engine("sqlite:///:memory:")
    with eng.begin() as conn:
        conn.exec_driver_sql("CREATE TABLE alembic_version (version_num VARCHAR(32) PRIMARY KEY)")
        for v in versions:
            conn.exec_driver_sql("INSERT INTO alembic_version VALUES (?)", (v,))
    return eng


def _make_temp_mig_dir(tmpdir, revs):
    mig_dir = os.path.join(tmpdir, "mig")
    ver_dir = os.path.join(mig_dir, "versions")
    os.makedirs(ver_dir)
    with open(os.path.join(mig_dir, "script.py.mako"), "w") as f:
        f.write("${upgrades}\n")
    with open(os.path.join(mig_dir, "env.py"), "w") as f:
        f.write("# stub\n")
    for rev, down in revs:
        with open(os.path.join(ver_dir, f"{rev}.py"), "w") as f:
            f.write(
                f"revision = {rev!r}\n"
                f"down_revision = {down!r}\n"
                "branch_labels = None\n"
                "depends_on = None\n"
                "def upgrade(): pass\n"
                "def downgrade(): pass\n"
            )
    return mig_dir


def test_1_database_at_latest_single_head():
    """1. Database at the latest single head passes verify_alembic_schema."""
    eng = _make_sqlite_with_versions(["c0d1e2f3a4b5"])
    try:
        revs = verify_alembic_schema(target_engine=eng, script_location=MIGRATIONS_DIR)
        assert revs == ["c0d1e2f3a4b5"]
    finally:
        eng.dispose()


def test_2_and_3_multiple_legitimate_heads_and_missing_branch():
    """2. Multi-head graph passes with both heads; 3. missing one branch fails."""
    with tempfile.TemporaryDirectory() as tmpdir:
        mig_dir = _make_temp_mig_dir(
            tmpdir,
            [("rev_root", None), ("rev_a", "rev_root"), ("rev_b", "rev_root")],
        )
        eng_missing = _make_sqlite_with_versions(["rev_a"])
        try:
            with pytest.raises(RuntimeError, match="missing head"):
                verify_alembic_schema(target_engine=eng_missing, script_location=mig_dir)
        finally:
            eng_missing.dispose()

        eng_both = _make_sqlite_with_versions(["rev_a", "rev_b"])
        try:
            assert verify_alembic_schema(target_engine=eng_both, script_location=mig_dir) == [
                "rev_a",
                "rev_b",
            ]
        finally:
            eng_both.dispose()


def test_4_database_with_unknown_revision():
    """4. Database containing an unknown revision is rejected with diagnostic info."""
    eng = _make_sqlite_with_versions(["deadbeef1234"])
    try:
        with pytest.raises(RuntimeError, match="unknown revision"):
            verify_alembic_schema(target_engine=eng, script_location=MIGRATIONS_DIR)
    finally:
        eng.dispose()


def test_5_invalid_target_schema():
    """5. Incorrect/invalid target schema is rejected immediately."""
    eng = _make_sqlite_with_versions(["a8b9c0d1e2f3"])
    try:
        with pytest.raises(RuntimeError, match="Invalid target schema"):
            verify_alembic_schema(
                target_engine=eng,
                script_location=MIGRATIONS_DIR,
                target_schema="public; DROP TABLE users;--",
            )
    finally:
        eng.dispose()


def test_6_disconnected_branches_detected():
    """6. Migration graph with disconnected branches/multiple heads is caught when single head is required."""
    with tempfile.TemporaryDirectory() as tmpdir:
        mig_dir = _make_temp_mig_dir(
            tmpdir,
            [("rev_1", None), ("rev_2", None)],
        )
        eng = _make_sqlite_with_versions(["rev_1", "rev_2"])
        try:
            with pytest.raises(RuntimeError, match="disconnected branches / multiple heads"):
                verify_alembic_schema(
                    target_engine=eng,
                    script_location=mig_dir,
                    allow_multiple_heads=False,
                )
        finally:
            eng.dispose()


def test_7_merge_migration_and_production_graph_continuity():
    """7. Merge migration e6f7a8b9c0d1 contains both expected parents and leads to single head c0d1e2f3a4b5."""
    cfg = Config(os.path.join(BACKEND_DIR, "alembic.ini"))
    cfg.set_main_option("script_location", MIGRATIONS_DIR)
    sd = ScriptDirectory.from_config(cfg)

    heads = sd.get_heads()
    assert heads == ["c0d1e2f3a4b5"]

    merge_rev = sd.get_revision("e6f7a8b9c0d1")
    assert merge_rev is not None
    assert set(merge_rev.down_revision) == {"d5e6f7a8b9c0", "f5a6b7c8d9e0"}

    # Verify both c4d5e6f7a8b9 and f5a6b7c8d9e0 are ancestors of c0d1e2f3a4b5
    ancestors = {r.revision for r in sd.iterate_revisions("c0d1e2f3a4b5", "base")}
    assert "c4d5e6f7a8b9" in ancestors
    assert "f5a6b7c8d9e0" in ancestors
    assert "e6f7a8b9c0d1" in ancestors
    assert "f7a8b9c0d1e2" in ancestors
    assert "a8b9c0d1e2f3" in ancestors
    assert "b9c0d1e2f3a4" in ancestors


def test_8_outdated_two_branch_db_rejected_by_startup_check():
    """8. Simulates the exact startup failure when DB is at ['c4d5e6f7a8b9', 'f5a6b7c8d9e0'] while head is a8b9c0d1e2f3."""
    eng = _make_sqlite_with_versions(["c4d5e6f7a8b9", "f5a6b7c8d9e0"])
    try:
        with pytest.raises(RuntimeError, match="do not match expected Alembic head"):
            verify_alembic_schema(target_engine=eng, script_location=MIGRATIONS_DIR)
    finally:
        eng.dispose()


def test_9_startup_check_distinguishes_dns_network_auth_ssl_and_missing_table():
    """9. verify_alembic_schema distinguishes DNS/network/auth/SSL failures from missing alembic_version."""
    from unittest.mock import MagicMock
    from sqlalchemy.exc import OperationalError

    cases = [
        ('could not translate host name "db.example.supabase.co" to address: No such host is known.', "DNS resolution failed"),
        ("could not connect to server: Connection refused", "network connection failed"),
        ('password authentication failed for user "postgres"', "authentication failed"),
        ("SSL connection has been closed unexpectedly", "SSL/TLS connection failed"),
        ('relation "alembic_version" does not exist', "Schema migration required"),
    ]
    for err_msg, expected_match in cases:
        fake_eng = MagicMock()
        fake_eng.dialect.name = "postgresql"
        fake_eng.url.drivername = "postgresql"
        fake_eng.url.host = "db.example.supabase.co"
        fake_eng.url.database = "postgres"
        fake_eng.connect.side_effect = OperationalError("SELECT 1", {}, Exception(err_msg))

        with pytest.raises(RuntimeError, match=expected_match):
            verify_alembic_schema(target_engine=fake_eng, script_location=MIGRATIONS_DIR)
