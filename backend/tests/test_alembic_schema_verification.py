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
    eng = _make_sqlite_with_versions(["d7e8f9a0b1c2"])
    try:
        revs = verify_alembic_schema(target_engine=eng, script_location=MIGRATIONS_DIR)
        assert revs == ["d7e8f9a0b1c2"]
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
    """7. Merge migrations e6f7a8b9c0d1 and d7e8f9a0b1c2 contain expected parents and lead to single head d7e8f9a0b1c2."""
    cfg = Config(os.path.join(BACKEND_DIR, "alembic.ini"))
    cfg.set_main_option("script_location", MIGRATIONS_DIR)
    sd = ScriptDirectory.from_config(cfg)

    heads = sd.get_heads()
    assert heads == ["d7e8f9a0b1c2"]

    merge_rev = sd.get_revision("e6f7a8b9c0d1")
    assert merge_rev is not None
    assert set(merge_rev.down_revision) == {"d5e6f7a8b9c0", "f5a6b7c8d9e0"}

    mis_merge_rev = sd.get_revision("d7e8f9a0b1c2")
    assert mis_merge_rev is not None
    assert set(mis_merge_rev.down_revision) == {"c0d1e2f3a4b5", "c6d7e8f9a0b1"}

    # Verify both CRM/BMS and MIS branches are ancestors of d7e8f9a0b1c2
    ancestors = {r.revision for r in sd.iterate_revisions("d7e8f9a0b1c2", "base")}
    assert "c4d5e6f7a8b9" in ancestors
    assert "f5a6b7c8d9e0" in ancestors
    assert "e6f7a8b9c0d1" in ancestors
    assert "f7a8b9c0d1e2" in ancestors
    assert "a8b9c0d1e2f3" in ancestors
    assert "b9c0d1e2f3a4" in ancestors
    assert "c0d1e2f3a4b5" in ancestors
    assert "c6d7e8f9a0b1" in ancestors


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


def test_10_upgrade_from_a8b9c0d1e2f3_to_c0d1e2f3a4b5_preserves_data_and_is_idempotent():
    """10. Upgrading from a8b9c0d1e2f3 -> b9c0d1e2f3a4 -> c0d1e2f3a4b5 preserves existing data and is idempotent."""
    from alembic import command
    from sqlalchemy import inspect, text

    with tempfile.TemporaryDirectory() as tmpdir:
        db_path = os.path.join(tmpdir, "test_upgrade_chain.db").replace("\\", "/")
        eng = create_engine(f"sqlite:///{db_path}")
        try:
            cfg = Config(os.path.join(BACKEND_DIR, "alembic.ini"))
            cfg.set_main_option("script_location", MIGRATIONS_DIR)
            cfg.set_main_option("sqlalchemy.url", f"sqlite:///{db_path}")

            # 1. Create baseline schema at production's previous revision a8b9c0d1e2f3
            with eng.begin() as conn:
                conn.exec_driver_sql("CREATE TABLE alembic_version (version_num VARCHAR(32) NOT NULL PRIMARY KEY)")
                conn.exec_driver_sql("INSERT INTO alembic_version (version_num) VALUES ('a8b9c0d1e2f3')")
                conn.exec_driver_sql("CREATE TABLE crm_currencies (id VARCHAR(36) PRIMARY KEY, code VARCHAR(10))")
                conn.exec_driver_sql(
                    "CREATE TABLE accounts ("
                    "id VARCHAR(36) PRIMARY KEY, account_id VARCHAR(50), name VARCHAR(255), "
                    "address_reconciliation_status VARCHAR(30) NOT NULL, is_active BOOLEAN NOT NULL)"
                )
                conn.exec_driver_sql(
                    "CREATE TABLE crm_price_lists ("
                    "id VARCHAR(36) PRIMARY KEY, name VARCHAR(255) NOT NULL, "
                    "currency VARCHAR(10) NOT NULL, is_active BOOLEAN NOT NULL)"
                )
                conn.exec_driver_sql(
                    "CREATE TABLE crm_price_list_items ("
                    "id VARCHAR(36) PRIMARY KEY, price_list_id VARCHAR(36) NOT NULL, "
                    "service_id VARCHAR(36) NOT NULL, rate NUMERIC(18,4) NOT NULL, is_active BOOLEAN NOT NULL)"
                )
                conn.exec_driver_sql(
                    "CREATE TABLE crm_opportunities ("
                    "id VARCHAR(36) PRIMARY KEY, opportunity_id VARCHAR(50) NOT NULL, name VARCHAR(255) NOT NULL, "
                    "account_id VARCHAR(36), status VARCHAR(50) NOT NULL, stage VARCHAR(50) NOT NULL, "
                    "currency VARCHAR(10) NOT NULL)"
                )
                conn.exec_driver_sql(
                    "CREATE TABLE crm_opportunity_items ("
                    "id VARCHAR(36) PRIMARY KEY, opportunity_id VARCHAR(36) NOT NULL, "
                    "service_id VARCHAR(36) NOT NULL, quantity INTEGER NOT NULL)"
                )

                # Seed representative existing customer & pricing records at a8b9c0d1e2f3
                conn.execute(text(
                    "INSERT INTO accounts (id, account_id, name, address_reconciliation_status, is_active) "
                    "VALUES ('acc-test-1', 'ACC-0001', 'Legacy Customer Pvt Ltd', 'NOT_REVIEWED', 1)"
                ))
                conn.execute(text(
                    "INSERT INTO crm_price_lists (id, name, currency, is_active) "
                    "VALUES ('pl-test-1', 'Standard Price List 2026', 'INR', 1)"
                ))
                conn.execute(text(
                    "INSERT INTO crm_opportunities (id, opportunity_id, name, account_id, status, stage, currency) "
                    "VALUES ('opp-test-1', 'OPP-0001', 'Legacy Deal', 'acc-test-1', 'Open', 'Enquiry', 'INR')"
                ))
                conn.execute(text(
                    "INSERT INTO crm_opportunity_items (id, opportunity_id, service_id, quantity) "
                    "VALUES ('oi-test-1', 'opp-test-1', 'svc-1', 2)"
                ))

            # Verify startup check fails at a8b9c0d1e2f3 (reproducing the Render deployment error)
            with pytest.raises(RuntimeError, match="missing head\\(s\\): \\['d7e8f9a0b1c2'\\]"):
                verify_alembic_schema(target_engine=eng, script_location=MIGRATIONS_DIR)

            # 2. Upgrade through b9c0d1e2f3a4 to c0d1e2f3a4b5
            with eng.connect() as conn:
                cfg.attributes["connection"] = conn
                cfg.attributes["target_schema"] = "public"
                command.upgrade(cfg, "c0d1e2f3a4b5")

            # 3. Run upgrade c0d1e2f3a4b5 a second time (idempotency check)
            with eng.connect() as conn:
                cfg.attributes["connection"] = conn
                cfg.attributes["target_schema"] = "public"
                command.upgrade(cfg, "c0d1e2f3a4b5")

            # 4. Simulate merged head state and verify schema check passes with existing records intact
            with eng.begin() as conn:
                conn.exec_driver_sql("UPDATE alembic_version SET version_num = 'd7e8f9a0b1c2'")
            assert verify_alembic_schema(target_engine=eng, script_location=MIGRATIONS_DIR) == ["d7e8f9a0b1c2"]

            insp = inspect(eng)
            assert {"currency_id", "currency"}.issubset({c["name"] for c in insp.get_columns("accounts")})
            assert {"price_list_id", "start_date", "end_date", "currency_id"}.issubset(
                {c["name"] for c in insp.get_columns("crm_price_lists")}
            )
            assert "price_list_id" in {c["name"] for c in insp.get_columns("crm_opportunities")}
            assert {"unit_price", "total_price", "currency"}.issubset(
                {c["name"] for c in insp.get_columns("crm_opportunity_items")}
            )

            with eng.connect() as conn:
                acc_name = conn.execute(text("SELECT name FROM accounts WHERE id = 'acc-test-1'")).scalar_one()
                pl_name = conn.execute(text("SELECT name FROM crm_price_lists WHERE id = 'pl-test-1'")).scalar_one()
                opp_name = conn.execute(text("SELECT name FROM crm_opportunities WHERE id = 'opp-test-1'")).scalar_one()
                oi_row = conn.execute(text(
                    "SELECT quantity, unit_price, total_price, currency FROM crm_opportunity_items WHERE id = 'oi-test-1'"
                )).fetchone()
                assert acc_name == "Legacy Customer Pvt Ltd"
                assert pl_name == "Standard Price List 2026"
                assert opp_name == "Legacy Deal"
                assert oi_row[0] == 2
                assert float(oi_row[1]) == 0.0
                assert float(oi_row[2]) == 0.0
                assert oi_row[3] == "INR"
        finally:
            eng.dispose()


def test_11_alembic_get_url_uses_database_url_only_and_preserves_guards(monkeypatch):
    """11. Alembic get_url() uses DATABASE_URL (without MIGRATION_DATABASE_URL) while keeping fail-closed guards."""
    from unittest.mock import patch
    from migrations import env as alembic_env

    monkeypatch.delenv("MIGRATION_DATABASE_URL", raising=False)
    monkeypatch.delenv("ALLOW_PRODUCTION_MIGRATIONS", raising=False)
    monkeypatch.setenv(
        "DATABASE_URL",
        "postgres://dev_user:dev_pass@ep-bold-mud-b5210bnt.c-7.us-east-2.aws.neon.tech/neondb?sslmode=require",
    )
    monkeypatch.setenv("ENVIRONMENT", "development")

    with patch.object(alembic_env.context, "get_x_argument", return_value={}):
        resolved = alembic_env.get_url()
        assert resolved.startswith("postgresql://")
        assert "ep-bold-mud-b5210bnt.c-7.us-east-2.aws.neon.tech/neondb" in resolved

        # Production guard still blocks without ALLOW_PRODUCTION_MIGRATIONS=true
        monkeypatch.setenv("ENVIRONMENT", "production")
        with pytest.raises(RuntimeError, match="PRODUCTION SAFETY GUARD TRIGGERED"):
            alembic_env.get_url()

        # Production guard passes when ALLOW_PRODUCTION_MIGRATIONS=true
        monkeypatch.setenv("ALLOW_PRODUCTION_MIGRATIONS", "true")
        resolved_prod = alembic_env.get_url()
        assert resolved_prod.startswith("postgresql://")
