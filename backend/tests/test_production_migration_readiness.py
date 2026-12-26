"""
Production Migration Readiness & Cross-Module Data Preservation Tests.

Tests the Alembic migration graph from production baseline a4b5c6d7e8f9
through both Branch A (Quotation Mgmt / Opp Items / Opp Enhancements) and
Branch B (Phase 3 / Audit / PI / Breakfast) to the merge head e6f7a8b9c0d1.
"""
import importlib.util
import os
import tempfile
import uuid
from datetime import datetime, timezone

from alembic import command
from alembic.config import Config
from alembic.script import ScriptDirectory
import pytest
from sqlalchemy import create_engine, inspect, text

from app.models import Base

BACKEND_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
ALEMBIC_INI = os.path.join(BACKEND_DIR, "alembic.ini")


def _alembic_config(db_url: str) -> Config:
    cfg = Config(ALEMBIC_INI)
    cfg.set_main_option("script_location", os.path.join(BACKEND_DIR, "migrations"))
    cfg.set_main_option("sqlalchemy.url", db_url)
    return cfg


def test_alembic_single_merge_head_and_graph_integrity():
    cfg = _alembic_config("sqlite:///:memory:")
    script = ScriptDirectory.from_config(cfg)
    heads = script.get_heads()
    assert heads == ["c0d1e2f3a4b5"], f"Expected single head c0d1e2f3a4b5, got {heads}"

    merge_rev = script.get_revision("e6f7a8b9c0d1")
    assert set(merge_rev.down_revision) == {"d5e6f7a8b9c0", "f5a6b7c8d9e0"}

    ancestors = {rev.revision for rev in script.iterate_revisions("c0d1e2f3a4b5", "base")}
    expected_pending = {
        "a2b3c4d5e6f7",
        "b3c4d5e6f7a8",
        "c4d5e6f7a8b9",
        "d5e6f7a8b9c0",
        "b1c2d3e4f5a6",
        "c2d3e4f5a6b7",
        "d3e4f5a6b7c8",
        "e4f5a6b7c8d9",
        "f5a6b7c8d9e0",
        "e6f7a8b9c0d1",
        "f7a8b9c0d1e2",
        "a8b9c0d1e2f3",
        "b9c0d1e2f3a4",
        "c0d1e2f3a4b5",
        "a4b5c6d7e8f9",
    }
    assert expected_pending.issubset(ancestors)


def test_all_orm_tables_covered_by_revy_app_user_permission_matrix():
    e4_path = os.path.join(
        BACKEND_DIR, "migrations", "versions",
        "e4f5a6b7c8d9_crm_pi_legacy_origin_nullable_quote_and_immutability.py",
    )
    e6_path = os.path.join(
        BACKEND_DIR, "migrations", "versions",
        "e6f7a8b9c0d1_merge_crm_quotation_and_phase3_heads.py",
    )
    spec_e4 = importlib.util.spec_from_file_location("e4_mod", e4_path)
    mod_e4 = importlib.util.module_from_spec(spec_e4)
    spec_e4.loader.exec_module(mod_e4)

    spec_e6 = importlib.util.spec_from_file_location("e6_mod", e6_path)
    mod_e6 = importlib.util.module_from_spec(spec_e6)
    spec_e6.loader.exec_module(mod_e6)

    granted = set(
        mod_e4.APP_USER_SELECT_ONLY_TABLES
        + mod_e4.APP_USER_SELECT_INSERT_TABLES
        + mod_e4.APP_USER_SELECT_INSERT_UPDATE_TABLES
        + mod_e4.APP_USER_SELECT_INSERT_DELETE_TABLES
        + mod_e4.APP_USER_FULL_DML_TABLES
        + ("crm_opportunity_quotations",)
        + mod_e6.NEW_CRM_SEL_INS_UPD_TABLES
        + mod_e6.NEW_CRM_SEL_INS_DEL_TABLES
        + mod_e6.NEW_CRM_FULL_DML_TABLES
    )
    orm_tables = set(Base.metadata.tables.keys())
    missing = sorted(orm_tables - granted)
    assert missing == [], f"ORM tables missing from revy_app_user permission matrix: {missing}"


def test_isolated_upgrade_from_production_baseline_preserves_data(monkeypatch):
    with tempfile.TemporaryDirectory() as tmpdir:
        db_path = os.path.join(tmpdir, "prod_sim.db")
        db_url = f"sqlite:///{db_path}"
        monkeypatch.setenv("ALLOW_PUBLIC_SCHEMA_MIGRATION", "true")
        monkeypatch.setenv("TESTING", "1")
        cfg = _alembic_config(db_url)
        engine = create_engine(db_url, connect_args={"check_same_thread": False})
        try:
            # 1. Create production baseline a4b5c6d7e8f9 schema on isolated SQLite DB
            with engine.begin() as conn:
                conn.exec_driver_sql("CREATE TABLE users (id VARCHAR(36) PRIMARY KEY)")
                conn.exec_driver_sql("CREATE TABLE contacts (id VARCHAR(36) PRIMARY KEY)")
                conn.exec_driver_sql("CREATE TABLE crm_services (id VARCHAR(36) PRIMARY KEY)")
                conn.exec_driver_sql(
                    "CREATE TABLE accounts ("
                    "id VARCHAR(36) PRIMARY KEY, account_id VARCHAR(50), name VARCHAR(255), "
                    "address TEXT, billing_address TEXT, shipping_address TEXT, "
                    "city VARCHAR(100), state VARCHAR(100), country VARCHAR(100), "
                    "parent_account_id VARCHAR(36), created_at DATETIME, updated_at DATETIME)"
                )
                conn.exec_driver_sql(
                    "CREATE TABLE crm_currencies ("
                    "id VARCHAR(36) PRIMARY KEY, code VARCHAR(10), name VARCHAR(100), "
                    "symbol VARCHAR(10), is_default BOOLEAN, is_active BOOLEAN, "
                    "created_at DATETIME, updated_at DATETIME)"
                )
                conn.exec_driver_sql(
                    "CREATE TABLE crm_opportunities ("
                    "id VARCHAR(36) PRIMARY KEY, opportunity_id VARCHAR(50), name VARCHAR(255), "
                    "account_id VARCHAR(36), stage VARCHAR(50), estimated_value NUMERIC(14,2), "
                    "currency VARCHAR(10), business_area VARCHAR(50), is_active BOOLEAN, "
                    "created_at DATETIME, updated_at DATETIME)"
                )
                conn.exec_driver_sql(
                    "CREATE TABLE audit_logs ("
                    "id VARCHAR(36) PRIMARY KEY, audit_id VARCHAR(50), timestamp DATETIME, "
                    "application VARCHAR(50), action VARCHAR(100), performed_by_employee_id VARCHAR(50), "
                    "performed_by_name VARCHAR(255), role_used VARCHAR(100), target_record_id VARCHAR(100), "
                    "details TEXT, created_at DATETIME)"
                )
                conn.exec_driver_sql("CREATE TABLE lead_communications (id VARCHAR(36) PRIMARY KEY, lead_id VARCHAR(36))")
                conn.exec_driver_sql(
                    "CREATE TABLE crm_opportunity_quotations ("
                    "id VARCHAR(36) PRIMARY KEY, quotation_number VARCHAR(50), opportunity_id VARCHAR(36), "
                    "revision_number INTEGER, is_active BOOLEAN, status VARCHAR(50), title VARCHAR(255), "
                    "subtotal NUMERIC(14,2), total_tax NUMERIC(14,2), amount NUMERIC(14,2), "
                    "approved_at DATETIME, updated_at DATETIME, created_at DATETIME)"
                )
                conn.exec_driver_sql(
                    "CREATE TABLE crm_opportunity_quotation_items ("
                    "id VARCHAR(36) PRIMARY KEY, quotation_id VARCHAR(36), quantity NUMERIC(12,2), "
                    "unit_price NUMERIC(14,2), total_price NUMERIC(14,2))"
                )
                conn.exec_driver_sql(
                    "CREATE TABLE crm_proforma_invoices ("
                    "id VARCHAR(36) PRIMARY KEY, pi_number VARCHAR(50), opportunity_id VARCHAR(36), "
                    "quotation_id VARCHAR(36) NOT NULL, account_id VARCHAR(36), status VARCHAR(50), "
                    "created_at DATETIME)"
                )
                conn.exec_driver_sql(
                    "CREATE TABLE crm_proforma_invoice_revisions ("
                    "id VARCHAR(36) PRIMARY KEY, proforma_invoice_id VARCHAR(36), revision_number INTEGER, "
                    "tax_type VARCHAR(50), total_tax NUMERIC(14,2), grand_total NUMERIC(14,2))"
                )
                conn.exec_driver_sql("CREATE TABLE crm_proforma_invoice_items (id VARCHAR(36) PRIMARY KEY, revision_id VARCHAR(36))")
                conn.exec_driver_sql("CREATE TABLE alembic_version (version_num VARCHAR(32) NOT NULL PRIMARY KEY)")
                conn.exec_driver_sql("INSERT INTO alembic_version (version_num) VALUES ('a4b5c6d7e8f9')")

            acc_id = str(uuid.uuid4())
            opp_id = str(uuid.uuid4())
            bf_audit_id = str(uuid.uuid4())
            crm_audit_id = str(uuid.uuid4())
            curr_id = str(uuid.uuid4())
            now = datetime.now(timezone.utc)

            with engine.begin() as conn:
                conn.execute(
                    text(
                        "INSERT INTO accounts (id, account_id, name, address, city, state, country, created_at, updated_at) "
                        "VALUES (:id, 'ACC-0001', 'Legacy Account', 'Plot 12, Old Ind Area', 'Vadodara', 'Gujarat', 'India', :now, :now)"
                    ),
                    {"id": acc_id, "now": now},
                )
                conn.execute(
                    text(
                        "INSERT INTO crm_currencies (id, code, name, symbol, is_default, is_active, created_at, updated_at) "
                        "VALUES (:id, 'INR', 'Indian Rupee', '₹', 1, 1, :now, :now)"
                    ),
                    {"id": curr_id, "now": now},
                )
                conn.execute(
                    text(
                        "INSERT INTO crm_opportunities (id, opportunity_id, name, account_id, stage, estimated_value, currency, business_area, is_active, created_at, updated_at) "
                        "VALUES (:id, 'OPP-0001', 'Legacy WWT Opp', :acc_id, 'Enquiry', 100000, 'INR', 'Wastewater Treatment (WWT)', 1, :now, :now)"
                    ),
                    {"id": opp_id, "acc_id": acc_id, "now": now},
                )
                # Legitimate Breakfast audit log must NOT be reclassified to CRM
                conn.execute(
                    text(
                        "INSERT INTO audit_logs (id, audit_id, application, action, performed_by_employee_id, performed_by_name, role_used, details, timestamp, created_at) "
                        "VALUES (:id, 'AUD-BF-1', 'BREAKFAST', 'BREAKFAST_RECORD_CREATED', 'EMP-1', 'Test User', 'BMS_EMPLOYEE', 'Submitted breakfast', :now, :now)"
                    ),
                    {"id": bf_audit_id, "now": now},
                )
                # Legacy CRM audit log stamped BREAKFAST should be reclassified to CRM
                conn.execute(
                    text(
                        "INSERT INTO audit_logs (id, audit_id, application, action, target_record_id, performed_by_employee_id, performed_by_name, role_used, details, timestamp, created_at) "
                        "VALUES (:id, 'AUD-CRM-1', 'BREAKFAST', 'CRM_ACCOUNT_CREATED', :acc_id, 'EMP-1', 'Test User', 'CRM_ADMIN', 'Created account', :now, :now)"
                    ),
                    {"id": crm_audit_id, "acc_id": acc_id, "now": now},
                )

            # 2. Upgrade from a4b5c6d7e8f9 to single merge head
            with engine.connect() as conn:
                cfg.attributes["connection"] = conn
                cfg.attributes["target_schema"] = "public"
                command.upgrade(cfg, "head")

            insp = inspect(engine)
            tables = set(insp.get_table_names())
            for expected_tbl in (
                "crm_price_lists",
                "crm_price_list_items",
                "crm_quotations",
                "crm_quotation_items",
                "crm_opportunity_items",
                "crm_opportunity_additional_contacts",
                "breakfast_temporary_requests",
            ):
                assert expected_tbl in tables, f"Missing migrated table: {expected_tbl}"

            with engine.connect() as conn:
                acc_row = conn.execute(
                    text("SELECT address, address_reconciliation_status FROM accounts WHERE id = :id"),
                    {"id": acc_id},
                ).fetchone()
                assert acc_row[0] == "Plot 12, Old Ind Area"
                assert acc_row[1] == "PARTIALLY_RECONCILED"

                opp_row = conn.execute(
                    text("SELECT business_area, currency_id FROM crm_opportunities WHERE id = :id"),
                    {"id": opp_id},
                ).fetchone()
                assert opp_row[0] == "WWT"
                assert opp_row[1] == curr_id

                bf_app = conn.execute(
                    text("SELECT application FROM audit_logs WHERE id = :id"),
                    {"id": bf_audit_id},
                ).scalar_one()
                assert bf_app == "BREAKFAST"

                crm_app = conn.execute(
                    text("SELECT application FROM audit_logs WHERE id = :id"),
                    {"id": crm_audit_id},
                ).scalar_one()
                assert crm_app == "CRM"

        finally:
            engine.dispose()


def test_a2b3c4d5e6f7_downgrade_partial_tables_and_preserves_unrelated(monkeypatch):
    with tempfile.TemporaryDirectory() as tmpdir:
        db_path = os.path.join(tmpdir, "partial_downgrade.db")
        db_url = f"sqlite:///{db_path}"
        monkeypatch.setenv("ALLOW_PUBLIC_SCHEMA_MIGRATION", "true")
        monkeypatch.setenv("TESTING", "1")
        cfg = _alembic_config(db_url)
        engine = create_engine(db_url, connect_args={"check_same_thread": False})
        try:
            with engine.begin() as conn:
                conn.exec_driver_sql("CREATE TABLE unrelated_keep_me (id VARCHAR(36) PRIMARY KEY)")
                conn.exec_driver_sql("CREATE TABLE crm_price_lists (id VARCHAR(36) PRIMARY KEY)")
                conn.exec_driver_sql("CREATE TABLE crm_quotations (id VARCHAR(36) PRIMARY KEY)")
                conn.exec_driver_sql("CREATE TABLE alembic_version (version_num VARCHAR(32) NOT NULL PRIMARY KEY)")
                conn.exec_driver_sql("INSERT INTO alembic_version (version_num) VALUES ('a2b3c4d5e6f7')")

            with engine.connect() as conn:
                cfg.attributes["connection"] = conn
                cfg.attributes["target_schema"] = "public"
                command.downgrade(cfg, "z3a4b5c6d7e8")

            tables = set(inspect(engine).get_table_names())
            assert "crm_price_lists" not in tables
            assert "crm_quotations" not in tables
            assert "unrelated_keep_me" in tables
        finally:
            engine.dispose()


def test_a2b3c4d5e6f7_fails_loudly_on_partial_preexisting_table(monkeypatch):
    with tempfile.TemporaryDirectory() as tmpdir:
        db_path = os.path.join(tmpdir, "partial_upgrade.db")
        db_url = f"sqlite:///{db_path}"
        monkeypatch.setenv("ALLOW_PUBLIC_SCHEMA_MIGRATION", "true")
        monkeypatch.setenv("TESTING", "1")
        cfg = _alembic_config(db_url)
        engine = create_engine(db_url, connect_args={"check_same_thread": False})
        try:
            with engine.begin() as conn:
                conn.exec_driver_sql("CREATE TABLE crm_price_lists (id VARCHAR(36) PRIMARY KEY)")
                conn.exec_driver_sql("CREATE TABLE alembic_version (version_num VARCHAR(32) NOT NULL PRIMARY KEY)")
                conn.exec_driver_sql("INSERT INTO alembic_version (version_num) VALUES ('z3a4b5c6d7e8')")

            with pytest.raises(RuntimeError, match="missing required columns"):
                with engine.connect() as conn:
                    cfg.attributes["connection"] = conn
                    cfg.attributes["target_schema"] = "public"
                    command.upgrade(cfg, "a2b3c4d5e6f7")
        finally:
            engine.dispose()


def test_merge_migration_schema_isolation_guard():
    e6_path = os.path.join(
        BACKEND_DIR, "migrations", "versions",
        "e6f7a8b9c0d1_merge_crm_quotation_and_phase3_heads.py",
    )
    spec_e6 = importlib.util.spec_from_file_location("e6_guard_mod", e6_path)
    mod_e6 = importlib.util.module_from_spec(spec_e6)
    spec_e6.loader.exec_module(mod_e6)

    class _FakeScalar:
        def __init__(self, val):
            self._val = val
        def scalar_one(self):
            return self._val

    class _FakeBind:
        def __init__(self, val):
            self._val = val
        def execute(self, _stmt):
            return _FakeScalar(self._val)

    assert mod_e6._validated_quoted_schema(_FakeBind("public")) == '"public"'
    assert mod_e6._validated_quoted_schema(_FakeBind("test_p3_0123456789ab")) == '"test_p3_0123456789ab"'
    with pytest.raises(RuntimeError, match="ISOLATION GUARD"):
        mod_e6._validated_quoted_schema(_FakeBind("malicious_schema"))
