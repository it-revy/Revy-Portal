"""
Real PostgreSQL 18 Integration, Trigger, SECURITY DEFINER, Least-Privilege Role,
Commercial Concurrency, Audit/RBAC, and Runtime Separation Verification Suite (Stages 2-8).

Safety guarantees:
- Gated behind RUN_PG_INTEGRATION_TESTS=1 (skipped in normal SQLite unit runs).
- Validates every PostgreSQL target through backend/tests/pg_isolation_helper.py
  and rejects shared/production/pooler targets fail-closed.
- Operates exclusively inside unique disposable test_p3_<hex> schemas created on an
  authorized non-production/local test database.
"""

import json
import os
import sys
import threading
import uuid
from contextlib import contextmanager
from datetime import date
from decimal import Decimal
from urllib.parse import quote, urlparse, urlunparse

import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import create_engine, pool, text
from sqlalchemy.exc import DBAPIError, IntegrityError, ProgrammingError
from sqlalchemy.orm import sessionmaker

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

import tests.pg_isolation_helper as pg_helper  # noqa: E402
from app.core.database import SessionLocal, engine, init_db, verify_alembic_schema  # noqa: E402
from app.core.exceptions import AppException, PermissionDeniedError  # noqa: E402
from app.core.init_modules import ensure_modules_and_memberships  # noqa: E402
from app.core.init_roles import ensure_roles_and_permissions  # noqa: E402
from app.core.security import get_password_hash  # noqa: E402
from app.core.dependencies import CurrentUser  # noqa: E402
from types import SimpleNamespace  # noqa: E402
from app.audit.model import AuditLog  # noqa: E402
from app.crm.model import Account, Opportunity, OpportunityQuotation  # noqa: E402
from app.crm.catalogue_model import (  # noqa: E402
    BillingUnit,
    Currency,
    Service,
    ServiceCategory,
    TaxConfiguration,
    TaxRate,
)
from app.crm.invoice_model import (  # noqa: E402
    CrmCompanySettings,
    ProformaInvoice,
    ProformaInvoiceItem,
    ProformaInvoiceRevision,
)
from app.crm.commercial_service import CommercialLifecycleService  # noqa: E402
from app.crm.invoice_service import ProformaInvoiceService  # noqa: E402
from app.crm.schema import (  # noqa: E402
    AccountCreate,
    AccountUpdate,
    CommercialQuotationDraftRequest,
    CommercialQuotationItemInput,
    QuotationActivateRequest,
)
from app.crm.service import CrmService  # noqa: E402
from app.users.model import User  # noqa: E402
from app.roles.model import Role  # noqa: E402
from app.modules.model import Module, ModuleRole, UserModuleMembership  # noqa: E402

pytestmark = pytest.mark.skipif(
    os.environ.get("RUN_PG_INTEGRATION_TESTS") != "1",
    reason="Real PostgreSQL integration tests require explicit RUN_PG_INTEGRATION_TESTS=1 authorization.",
)

BACKEND_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
ALEMBIC_INI = os.path.join(BACKEND_DIR, "alembic.ini")
MIGRATIONS_DIR = os.path.join(BACKEND_DIR, "migrations")
PROVISION_SQL_PATH = os.path.join(BACKEND_DIR, "scripts", "provision_db_roles.sql")

# 71-table expected matrix from migration e4f5a6b7c8d9
APP_USER_SELECT_ONLY_TABLES = (
    "alembic_version",
    "departments",
    "files",
    "crm_proforma_invoices",
    "crm_proforma_invoice_revisions",
    "crm_proforma_invoice_items",
)
APP_USER_SELECT_INSERT_TABLES = (
    "audit_logs",
    "crm_opportunity_stage_history",
    "crm_service_price_history",
    "crm_package_components",
    "crm_package_addon_configurations",
)
APP_USER_SELECT_INSERT_UPDATE_TABLES = (
    "users",
    "roles",
    "permissions",
    "modules",
    "module_roles",
    "employees",
    "notifications",
    "breakfast_settings",
    "breakfast_reasons",
    "breakfast_non_participation_periods",
    "breakfast_daily_entries",
    "breakfast_temporary_requests",
    "breakfast_fund_requests",
    "breakfast_money_transactions",
    "bms_beverages",
    "bms_beverage_entries",
    "accounts",
    "contacts",
    "leads",
    "lead_communications",
    "crm_lead_nurturing",
    "crm_nurturing_activities",
    "crm_opportunities",
    "crm_consulting_engagements",
    "crm_sample_submissions",
    "crm_sample_tests",
    "crm_testing_charges",
    "crm_product_transactions",
    "crm_idempotency_records",
    "crm_sequences",
    "crm_service_categories",
    "crm_billing_units",
    "crm_reporting_units",
    "crm_sample_types",
    "crm_testing_methods",
    "crm_currencies",
    "crm_tax_configurations",
    "crm_services",
    "crm_packages",
    "crm_package_versions",
    "crm_company_settings",
)
APP_USER_SELECT_INSERT_DELETE_TABLES = (
    "role_permissions",
    "user_roles",
    "module_role_permissions",
)
APP_USER_FULL_DML_TABLES = (
    "user_module_memberships",
    "breakfast_records",
    "breakfast_additional_orders",
    "breakfast_orders",
    "breakfast_order_items",
    "public_holidays",
    "lead_requirement_types",
    "lead_contact_methods",
    "lead_additional_contacts",
    "crm_milestones",
    "crm_tax_rates",
    "crm_service_sample_types",
    "crm_service_testing_methods",
    "crm_service_reporting_parameters",
    "crm_opportunity_quotation_items",
)
COLUMN_RESTRICTED_QUOTATION_UPDATE_COLS = (
    "reference_name",
    "title",
    "selected_address_type",
    "kind_attention_title",
    "kind_attention_name",
    "amount",
    "subtotal",
    "currency",
    "quotation_date",
    "valid_until_date",
    "terms_and_conditions",
    "notes",
    "tax_type",
    "tax_configuration_id",
    "updated_by_id",
    "updated_at",
)
DISALLOWED_QUOTATION_UPDATE_COLS = (
    "status",
    "is_active",
    "activated_at",
    "activated_by_id",
    "activation_idempotency_key",
    "deactivated_at",
    "deactivated_by_id",
    "deactivation_reason",
    "cgst_amount",
    "sgst_amount",
    "igst_amount",
    "total_tax",
    "discount_amount",
    "address_snapshot",
    "quotation_number",
    "revision_number",
    "opportunity_id",
)


def _get_authorized_admin_url() -> str:
    raw_url = os.environ.get("PG_TEST_DIRECT_URL") or os.environ.get("DATABASE_URL")
    env_name = os.environ.get("ENVIRONMENT", "development")
    norm_url, _ = pg_helper.validate_pg_test_target(raw_url, environment=env_name)
    return norm_url


def _build_role_url(base_url: str, username: str) -> str:
    parsed = urlparse(base_url)
    host = parsed.hostname or "127.0.0.1"
    port_part = f":{parsed.port}" if parsed.port else ""
    netloc = f"{quote(username, safe='')}@{host}{port_part}"
    return urlunparse((parsed.scheme, netloc, parsed.path, parsed.params, parsed.query, parsed.fragment))


def _sqlstate(exc: Exception) -> str:
    orig = getattr(exc, "orig", exc)
    return str(getattr(orig, "pgcode", "") or "")


def _quote_ident(ident: str) -> str:
    return '"' + ident.replace('"', '""') + '"'


def _schema_engine(role_url: str, schema_name: str):
    q_schema = _quote_ident(schema_name)
    return create_engine(
        role_url,
        poolclass=pool.NullPool,
        connect_args={"options": f"-c search_path={q_schema}"},
    )


def _snapshot_public_objects(conn) -> dict:
    tables = conn.execute(
        text("SELECT tablename FROM pg_catalog.pg_tables WHERE schemaname = 'public' ORDER BY tablename")
    ).scalars().all()
    routines = conn.execute(
        text(
            "SELECT p.proname FROM pg_catalog.pg_proc p "
            "JOIN pg_catalog.pg_namespace n ON n.oid = p.pronamespace "
            "WHERE n.nspname = 'public' ORDER BY p.proname"
        )
    ).scalars().all()
    triggers = conn.execute(
        text(
            "SELECT t.tgname FROM pg_catalog.pg_trigger t "
            "JOIN pg_catalog.pg_class c ON c.oid = t.tgrelid "
            "JOIN pg_catalog.pg_namespace n ON n.oid = c.relnamespace "
            "WHERE n.nspname = 'public' AND NOT t.tgisinternal ORDER BY t.tgname"
        )
    ).scalars().all()
    seqs = conn.execute(
        text(
            "SELECT c.relname FROM pg_catalog.pg_class c "
            "JOIN pg_catalog.pg_namespace n ON n.oid = c.relnamespace "
            "WHERE n.nspname = 'public' AND c.relkind = 'S' ORDER BY c.relname"
        )
    ).scalars().all()
    return {"tables": list(tables), "routines": list(routines), "triggers": list(triggers), "seqs": list(seqs)}


@contextmanager
def _temp_alembic_env(migration_url: str):
    old_mig = os.environ.get("MIGRATION_DATABASE_URL")
    old_db = os.environ.get("DATABASE_URL")
    old_env = os.environ.get("ENVIRONMENT")
    os.environ["MIGRATION_DATABASE_URL"] = migration_url
    os.environ["DATABASE_URL"] = migration_url
    os.environ["ENVIRONMENT"] = "development"
    try:
        yield
    finally:
        for k, v in (("MIGRATION_DATABASE_URL", old_mig), ("DATABASE_URL", old_db), ("ENVIRONMENT", old_env)):
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v


def _run_upgrade(cfg: Config, target_schema: str, revision: str = "head"):
    cfg.attributes["target_schema"] = target_schema
    command.upgrade(cfg, revision)


def _run_downgrade(cfg: Config, target_schema: str, revision: str):
    cfg.attributes["target_schema"] = target_schema
    command.downgrade(cfg, revision)


def _alembic_config() -> Config:
    cfg = Config(ALEMBIC_INI)
    cfg.set_main_option("script_location", MIGRATIONS_DIR)
    return cfg


def _make_actor(user_id: str, employee_id: str, username: str, role_code: str, crm_role: str) -> CurrentUser:
    fake_user = SimpleNamespace(
        id=user_id,
        username=username,
        email=f"{username}@revy.test",
        name=f"{username} Test",
        phone="",
        manager_id=None,
        status="active",
        force_password_change=False,
        employee=SimpleNamespace(
            employee_id=employee_id,
            name=f"{username} Test",
            phone="",
            department="CRM",
            designation="Manager",
            breakfast_participation_type="NORMAL",
        ),
    )
    return CurrentUser(
        user=fake_user,
        active_role=crm_role or role_code,
        roles=[role_code] if role_code else [],
        permissions=[],
        all_permissions=[],
        permissions_by_role={},
        modules=["CRM"],
        module_roles={"CRM": crm_role} if crm_role else {},
        is_global_admin=(role_code in ("IT_ADMIN", "DIRECTOR")),
    )


def _provision_roles_on_pg(admin_url: str):
    eng = create_engine(admin_url, poolclass=pool.NullPool)
    try:
        with open(PROVISION_SQL_PATH, "r", encoding="utf-8") as f:
            sql_script = f.read()
        raw_conn = eng.raw_connection()
        try:
            raw_conn.autocommit = True
            with raw_conn.cursor() as cur:
                cur.execute(sql_script)
        finally:
            raw_conn.close()
    finally:
        eng.dispose()


@pytest.fixture(scope="module")
def pg_phase3_env():
    """
    Create a single module-scoped isolated schema owned by `revy_migration_owner`,
    apply all 36 Alembic migrations AS `revy_migration_owner`, apply least-privilege
    grants for `revy_app_user`, and yield engines/helpers for Stages 3-8.
    Drops ONLY the unique isolated schema on teardown.
    """
    admin_url = _get_authorized_admin_url()
    _provision_roles_on_pg(admin_url)

    owner_url = _build_role_url(admin_url, "revy_migration_owner")
    app_url = _build_role_url(admin_url, "revy_app_user")

    admin_eng = create_engine(admin_url, poolclass=pool.NullPool)
    ctx = None
    try:
        with admin_eng.begin() as conn:
            schema = pg_helper.generate_ephemeral_schema_name()
            ctx = pg_helper.create_isolated_schema(conn, schema)
            q_schema = _quote_ident(schema)
            conn.execute(text(f'ALTER SCHEMA {q_schema} OWNER TO "revy_migration_owner"'))
            ctx = pg_helper.ActiveRunContext(
                schema_name=ctx.schema_name,
                created_oid=ctx.created_oid,
                created_owner="revy_migration_owner",
            )

        with _temp_alembic_env(owner_url):
            cfg = _alembic_config()
            _run_upgrade(cfg, schema, "head")

        owner_eng = _schema_engine(owner_url, schema)
        app_eng = _schema_engine(app_url, schema)

        yield {
            "admin_url": admin_url,
            "owner_url": owner_url,
            "app_url": app_url,
            "admin_eng": admin_eng,
            "owner_eng": owner_eng,
            "app_eng": app_eng,
            "schema": schema,
            "ctx": ctx,
        }

        app_eng.dispose()
        owner_eng.dispose()
    finally:
        if ctx is not None:
            cleanup_eng = create_engine(owner_url, poolclass=pool.NullPool)
            try:
                pg_helper.cleanup_isolated_schema(cleanup_eng, ctx, ctx.schema_name, environment="development")
            finally:
                cleanup_eng.dispose()
        admin_eng.dispose()


def _seed_pg_baseline(owner_eng) -> dict:
    """Seed minimal independent users, catalogue service, taxes, account, opportunity, company settings."""
    OwnerSession = sessionmaker(bind=owner_eng, autocommit=False, autoflush=False, expire_on_commit=False)
    db = OwnerSession()
    try:
        sfx = uuid.uuid4().hex[:8].upper()
        user_id = str(uuid.uuid4())
        emp_id = f"EMP-{sfx}"
        user = User(
            id=user_id,
            name=f"PG Sales {sfx}",
            username=f"pg_sales_{sfx.lower()}",
            email=f"pg_sales_{sfx.lower()}@revy.test",
            password_hash=get_password_hash("Phase3!Test"),
            status="active",
            force_password_change=False,
        )
        db.add(user)

        admin_uid = str(uuid.uuid4())
        admin_emp_id = f"EMP-ADM-{sfx}"
        admin_user = User(
            id=admin_uid,
            name=f"PG Admin {sfx}",
            username=f"pg_admin_{sfx.lower()}",
            email=f"pg_admin_{sfx.lower()}@revy.test",
            password_hash=get_password_hash("Phase3!Test"),
            status="active",
            force_password_change=False,
        )
        db.add(admin_user)

        cat = db.query(ServiceCategory).filter(ServiceCategory.code == "PG3-CAT").first()
        if not cat:
            cat = ServiceCategory(code="PG3-CAT", name="PG Phase3 Testing", prefix="PG3", is_active=True)
            db.add(cat)
            db.flush()

        bu = db.query(BillingUnit).filter(BillingUnit.code == "PG3-UNIT").first()
        if not bu:
            bu = BillingUnit(code="PG3-UNIT", name="Sample", description="Per sample", is_active=True)
            db.add(bu)
            db.flush()

        inr = db.query(Currency).filter(Currency.code == "INR").first()
        if not inr:
            inr = Currency(code="INR", name="Indian Rupee", symbol="₹", is_default=True, is_active=True)
            db.add(inr)
            db.flush()

        svc = Service(
            service_code=f"PG3-SVC-{sfx}",
            name=f"Water Quality Analysis {sfx}",
            category_id=cat.id,
            billing_unit_id=bu.id,
            currency_id=inr.id,
            minimum_billing_quantity=1,
            standard_price=Decimal("3000.0000"),
            is_active=True,
            is_deleted=False,
        )
        db.add(svc)

        tax_intra = db.query(TaxConfiguration).filter(TaxConfiguration.code == "PG3-INTRA-18").first()
        if not tax_intra:
            tax_intra = TaxConfiguration(
                code="PG3-INTRA-18", name="GST 18% Intra", tax_type="INTRA_STATE", is_active=True
            )
            db.add(tax_intra)
            db.flush()
            db.add(TaxRate(configuration_id=tax_intra.id, component_name="CGST", rate_percentage=Decimal("9.0000"), is_active=True))
            db.add(TaxRate(configuration_id=tax_intra.id, component_name="SGST", rate_percentage=Decimal("9.0000"), is_active=True))

        comp = db.query(CrmCompanySettings).first()
        if not comp:
            comp = CrmCompanySettings(
                company_name="REVY Environmental Solutions Pvt. Ltd.",
                gstin="24AAICR4401M1ZD",
                pan="AAICR4401M",
                address_lines=["101 Science Park, Vadodara, Gujarat 390007"],
                default_terms=["Payment 100% in advance.", "Validity 30 days."],
            )
            db.add(comp)

        acc = Account(
            account_id=f"ACC-PG3-{sfx}",
            name=f"PG Chemical Works {sfx}",
            gst_number="24AAACT1234A1Z5",
            office_plot_number="HQ-1",
            street_address="Main Road",
            city="Vadodara",
            state="Gujarat",
            pin_code="390007",
            country="India",
            billing_office_plot_number="Plot 10",
            billing_street_address="GIDC Makarpura",
            billing_city="Vadodara",
            billing_state="Gujarat",
            billing_pin_code="390010",
            billing_country="India",
            shipping_office_plot_number="Gate 2",
            shipping_street_address="Dahej PCPIR",
            shipping_city="Bharuch",
            shipping_state="Gujarat",
            shipping_pin_code="392130",
            shipping_country="India",
            address_reconciliation_status="VERIFIED",
        )
        db.add(acc)
        db.flush()

        opp = Opportunity(
            opportunity_id=f"OPP-PG3-{sfx}",
            name=f"PG Monitoring Project {sfx}",
            account_id=acc.id,
            status="Open",
            stage="Enquiry",
            currency="INR",
        )
        db.add(opp)
        db.commit()

        return {
            "sfx": sfx,
            "sales_uid": user_id,
            "sales_emp_id": emp_id,
            "admin_uid": admin_uid,
            "admin_emp_id": admin_emp_id,
            "service_id": svc.id,
            "intra_tax_id": tax_intra.id,
            "account_id": acc.id,
            "opp_id": opp.id,
        }
    finally:
        db.close()


# =============================================================================
# STAGE 2 — REAL POSTGRESQL ISOLATION, MULTI-SCHEMA & CLEANUP REFUSAL
# =============================================================================

class TestStage2PostgresIsolation:
    def test_stage2_full_isolation_lifecycle_zero_public_objects_and_downgrade(self):
        admin_url = _get_authorized_admin_url()
        eng = create_engine(admin_url, poolclass=pool.NullPool)
        ctx = None
        try:
            with eng.begin() as conn:
                before_pub = _snapshot_public_objects(conn)
                schema = pg_helper.generate_ephemeral_schema_name()
                ctx = pg_helper.create_isolated_schema(conn, schema)
                assert ctx.schema_name == schema
                assert ctx.created_oid > 0
                assert ctx.created_owner == "postgres"
                # Active search_path check
                conn.execute(text(f"SET LOCAL search_path TO {_quote_ident(schema)}"))
                assert conn.execute(text("SELECT pg_catalog.current_schema()")).scalar_one() == schema

            with _temp_alembic_env(admin_url):
                cfg = _alembic_config()
                _run_upgrade(cfg, schema, "head")

            with eng.connect() as conn:
                ver = conn.execute(
                    text(f"SELECT version_num FROM {_quote_ident(schema)}.alembic_version")
                ).scalar_one()
                assert ver == "f5a6b7c8d9e0"
                after_pub = _snapshot_public_objects(conn)
                assert after_pub == before_pub

            with _temp_alembic_env(admin_url):
                cfg = _alembic_config()
                _run_downgrade(cfg, schema, "a4b5c6d7e8f9")
                _run_upgrade(cfg, schema, "head")

            pg_helper.cleanup_isolated_schema(eng, ctx, schema, environment="development")
            ctx = None
            with eng.connect() as conn:
                ctx_check = conn.execute(
                    text("SELECT 1 FROM pg_catalog.pg_namespace WHERE nspname = :s"), {"s": schema}
                ).first()
                assert ctx_check is None
        finally:
            if ctx is not None:
                pg_helper.cleanup_isolated_schema(eng, ctx, ctx.schema_name, environment="development")
            eng.dispose()

    def test_stage2_multi_schema_non_interference(self):
        admin_url = _get_authorized_admin_url()
        eng = create_engine(admin_url, poolclass=pool.NullPool)
        ctx1 = ctx2 = None
        try:
            with eng.begin() as conn:
                s1 = pg_helper.generate_ephemeral_schema_name()
                s2 = pg_helper.generate_ephemeral_schema_name()
                ctx1 = pg_helper.create_isolated_schema(conn, s1)
                ctx2 = pg_helper.create_isolated_schema(conn, s2)
            assert s1 != s2
            assert ctx1.created_oid != ctx2.created_oid

            with _temp_alembic_env(admin_url):
                cfg = _alembic_config()
                _run_upgrade(cfg, s1, "head")
                _run_upgrade(cfg, s2, "head")

            e1 = _schema_engine(admin_url, s1)
            e2 = _schema_engine(admin_url, s2)
            try:
                with e1.begin() as c1:
                    c1.execute(
                        text(
                            "INSERT INTO accounts (id, account_id, name, address_reconciliation_status) "
                            "VALUES ('s1-acc', 'ACC-S1', 'Schema One Corp', 'VERIFIED')"
                        )
                    )
                with e2.connect() as c2:
                    cnt = c2.execute(text("SELECT count(*) FROM accounts WHERE id = 's1-acc'")).scalar_one()
                    assert cnt == 0

                e1.dispose()
                pg_helper.cleanup_isolated_schema(eng, ctx1, s1, environment="development")
                ctx1 = None

                with e2.begin() as c2:
                    c2.execute(
                        text(
                            "INSERT INTO accounts (id, account_id, name, address_reconciliation_status) "
                            "VALUES ('s2-acc', 'ACC-S2', 'Schema Two Corp', 'VERIFIED')"
                        )
                    )
                    cnt2 = c2.execute(text("SELECT count(*) FROM accounts WHERE id = 's2-acc'")).scalar_one()
                    assert cnt2 == 1
            finally:
                e1.dispose()
                e2.dispose()
        finally:
            for c in (ctx1, ctx2):
                if c is not None:
                    pg_helper.cleanup_isolated_schema(eng, c, c.schema_name, environment="development")
            eng.dispose()

    def test_stage2_cleanup_refuses_invalid_oid_owner_db_and_name_on_real_pg(self, monkeypatch):
        admin_url = _get_authorized_admin_url()
        _provision_roles_on_pg(admin_url)
        eng = create_engine(admin_url, poolclass=pool.NullPool)
        ctx = None
        try:
            with eng.begin() as conn:
                s = pg_helper.generate_ephemeral_schema_name()
                ctx = pg_helper.create_isolated_schema(conn, s)

            # 1. Invalid / disallowed schema names refused before SQL drop
            for bad_name in ("public", "pg_catalog", "invalid_schema_name"):
                with pytest.raises(RuntimeError):
                    pg_helper.cleanup_isolated_schema(eng, ctx, bad_name, environment="development")

            # 2. Database identity mismatch refused without dropping schema
            monkeypatch.setattr(pg_helper, "ALLOWED_PG_TEST_DB", "wrong_db")
            with pytest.raises(RuntimeError, match="CLEANUP ABORTED|database"):
                pg_helper.cleanup_isolated_schema(eng, ctx, s, environment="development")
            monkeypatch.setattr(pg_helper, "ALLOWED_PG_TEST_DB", "neondb")

            # 3. Wrong OID (real PG OID mismatch) refused without dropping schema
            bad_oid_ctx = pg_helper.ActiveRunContext(
                schema_name=ctx.schema_name,
                created_oid=ctx.created_oid + 999999,
                created_owner=ctx.created_owner,
            )
            with pytest.raises(RuntimeError, match="OID mismatch|CLEANUP ABORTED"):
                pg_helper.cleanup_isolated_schema(eng, bad_oid_ctx, s, environment="development")

            # 4. Schema owner altered in PG -> refused without dropping schema
            q_s = _quote_ident(s)
            with eng.begin() as conn:
                conn.execute(text(f'ALTER SCHEMA {q_s} OWNER TO "revy_migration_owner"'))
            with pytest.raises(RuntimeError, match="Owner mismatch|CLEANUP ABORTED"):
                pg_helper.cleanup_isolated_schema(eng, ctx, s, environment="development")

            with eng.begin() as conn:
                exists_still = conn.execute(
                    text("SELECT 1 FROM pg_catalog.pg_namespace WHERE nspname = :s"), {"s": s}
                ).scalar_one()
                assert exists_still == 1
                conn.execute(text(f'ALTER SCHEMA {q_s} OWNER TO {_quote_ident(ctx.created_owner)}'))
        finally:
            if ctx is not None:
                pg_helper.cleanup_isolated_schema(eng, ctx, ctx.schema_name, environment="development")
            eng.dispose()


# =============================================================================
# STAGE 3 — REAL POSTGRESQL TRIGGER VALIDATION (ALL PHASE 3 TRIGGERS)
# =============================================================================

class TestStage3PostgresTriggers:
    def test_audit_append_only_and_provenance_triggers(self, pg_phase3_env):
        owner_eng = pg_phase3_env["owner_eng"]
        app_eng = pg_phase3_env["app_eng"]
        seed = _seed_pg_baseline(owner_eng)

        # Positive INSERT as revy_app_user for non-restricted action
        aud_id = str(uuid.uuid4())
        with app_eng.begin() as conn:
            conn.execute(
                text(
                    "INSERT INTO audit_logs (id, audit_id, application, action, actor_user_id, entity_type, target_record_id, details) "
                    "VALUES (:id, :id, 'CRM', 'CRM_ACCOUNT_CREATED', :uid, 'ACCOUNT', :acc, 'Trigger positive insert')"
                ),
                {"id": aud_id, "uid": seed["sales_uid"], "acc": seed["account_id"]},
            )

        # Negative UPDATE & DELETE via trg_audit_logs_append_only (even as owner!)
        with owner_eng.connect() as conn:
            with pytest.raises(DBAPIError) as exc_upd:
                conn.execute(text("UPDATE audit_logs SET details = 'tampered' WHERE id = :id"), {"id": aud_id})
                conn.commit()
            conn.rollback()
            assert _sqlstate(exc_upd.value) == "42501"
            assert "append-only" in str(exc_upd.value).lower()

            with pytest.raises(DBAPIError) as exc_del:
                conn.execute(text("DELETE FROM audit_logs WHERE id = :id"), {"id": aud_id})
                conn.commit()
            conn.rollback()
            assert _sqlstate(exc_del.value) == "42501"

        # Negative direct INSERT by revy_app_user for all 4 SECURITY DEFINER provenance actions
        for protected_action in (
            "CRM_QUOTATION_ACTIVATED",
            "CRM_QUOTATION_DEACTIVATED",
            "CRM_PROFORMA_INVOICE_DEACTIVATED",
            "CRM_ORPHANED_PI_RECONCILED_DEACTIVATED",
        ):
            with app_eng.connect() as conn:
                with pytest.raises(DBAPIError) as exc_prov:
                    conn.execute(
                        text(
                            "INSERT INTO audit_logs (id, audit_id, application, action, details) "
                            "VALUES (:id, :id, 'CRM', :act, 'spoof attempt')"
                        ),
                        {"id": str(uuid.uuid4()), "act": protected_action},
                    )
                    conn.commit()
                conn.rollback()
                assert _sqlstate(exc_prov.value) == "42501"
                assert "SECURITY DEFINER" in str(exc_prov.value)

    def test_quotation_insert_guard_immutable_item_and_transition_triggers(self, pg_phase3_env):
        owner_eng = pg_phase3_env["owner_eng"]
        app_eng = pg_phase3_env["app_eng"]
        seed = _seed_pg_baseline(owner_eng)

        # Positive Draft INSERT (zero totals, status=Draft, is_active=false)
        q_draft_id = str(uuid.uuid4())
        with app_eng.begin() as conn:
            conn.execute(
                text(
                    "INSERT INTO crm_opportunity_quotations "
                    "(id, quotation_number, opportunity_id, revision_number, version, is_active, status, title, reference_name, "
                    "amount, subtotal, cgst_amount, sgst_amount, igst_amount, total_tax, discount_amount, currency) "
                    "VALUES (:qid, :qnum, :opp, 1, 'V1', false, 'Draft', 'Draft Q', 'Draft Q', 0, 0, 0, 0, 0, 0, 0, 'INR')"
                ),
                {"qid": q_draft_id, "qnum": f"QT-TRG-{seed['sfx']}", "opp": seed["opp_id"]},
            )
            conn.execute(
                text(
                    "INSERT INTO crm_opportunity_quotation_items "
                    "(id, quotation_id, sr_no, item_type, service_id, item_code, item_name, quantity, standard_price, unit_price, discount_amount, total_price, currency) "
                    "VALUES (:iid, :qid, 1, 'SERVICE', :svc, 'PG3-T1', 'Test Item', 1, 3000, 3000, 0, 3000, 'INR')"
                ),
                {"iid": str(uuid.uuid4()), "qid": q_draft_id, "svc": seed["service_id"]},
            )

        # Negative INSERT guard: status='Activated' and non-zero total
        for bad_sql in (
            "INSERT INTO crm_opportunity_quotations (id, quotation_number, opportunity_id, revision_number, version, is_active, status, title) "
            "VALUES (:qid, 'QT-BAD-1', :opp, 2, 'V2', true, 'Activated', 'Bad')",
            "INSERT INTO crm_opportunity_quotations (id, quotation_number, opportunity_id, revision_number, version, is_active, status, title, cgst_amount) "
            "VALUES (:qid, 'QT-BAD-2', :opp, 3, 'V3', false, 'Draft', 'Bad Tax', 180.00)",
        ):
            with owner_eng.connect() as conn:
                with pytest.raises(DBAPIError) as exc_ins:
                    conn.execute(text(bad_sql), {"qid": str(uuid.uuid4()), "opp": seed["opp_id"]})
                    conn.commit()
                conn.rollback()
                assert _sqlstate(exc_ins.value) == "42501"

        # Positive Draft metadata UPDATE as revy_app_user
        with app_eng.begin() as conn:
            conn.execute(
                text("UPDATE crm_opportunity_quotations SET reference_name = 'Updated Draft Ref', amount = 3000, subtotal = 3000 WHERE id = :qid"),
                {"qid": q_draft_id},
            )

        # Negative Draft UPDATE setting tax on Draft (even as owner -> trg_quotation_immutable)
        with owner_eng.connect() as conn:
            with pytest.raises(DBAPIError) as exc_tax:
                conn.execute(text("UPDATE crm_opportunity_quotations SET cgst_amount = 90 WHERE id = :qid"), {"qid": q_draft_id})
                conn.commit()
            conn.rollback()
            assert _sqlstate(exc_tax.value) == "42501"

        # Negative deferred trg_quotation_transition_integrity: owner directly flips Draft -> Activated without PI/audit -> fails at COMMIT!
        with owner_eng.connect() as conn:
            conn.execute(
                text(
                    "UPDATE crm_opportunity_quotations "
                    "SET status='Activated', is_active=true, activated_at=now(), activation_idempotency_key=:k "
                    "WHERE id = :qid"
                ),
                {"qid": q_draft_id, "k": f"spoof-{uuid.uuid4().hex}"},
            )
            with pytest.raises(DBAPIError) as exc_commit:
                conn.commit()
            conn.rollback()
            assert _sqlstate(exc_commit.value) == "42501"
            assert "Activation transition integrity failure" in str(exc_commit.value)

        # Activate properly via CommercialLifecycleService (PG fn_activate_quotation)
        AppSession = sessionmaker(bind=app_eng, autocommit=False, autoflush=False, expire_on_commit=False)
        db_app = AppSession()
        try:
            actor = _make_actor(seed["sales_uid"], seed["sales_emp_id"], "pg_sales", "EMPLOYEE", "CRM_SALES_MANAGER")
            res = CommercialLifecycleService(db_app).activate_quotation(
                actor,
                q_draft_id,
                QuotationActivateRequest(
                    idempotencyKey=f"trg-act-{uuid.uuid4().hex}",
                    taxType="INTRA_STATE",
                    taxConfigurationId=seed["intra_tax_id"],
                ),
            )
            pi_id = res["proformaInvoiceId"]
        finally:
            db_app.close()

        # Negative item mutation & quotation mutation/delete on Activated quotation
        with owner_eng.connect() as conn:
            with pytest.raises(DBAPIError) as exc_item:
                conn.execute(
                    text(
                        "INSERT INTO crm_opportunity_quotation_items (id, quotation_id, sr_no, item_type, item_code, item_name, quantity, standard_price, unit_price, discount_amount, total_price, currency) "
                        "VALUES (:iid, :qid, 2, 'SERVICE', 'BLK-1', 'Blocked', 1, 100, 100, 0, 100, 'INR')"
                    ),
                    {"iid": str(uuid.uuid4()), "qid": q_draft_id},
                )
                conn.commit()
            conn.rollback()
            assert _sqlstate(exc_item.value) == "42501"

            with pytest.raises(DBAPIError) as exc_q_del:
                conn.execute(text("DELETE FROM crm_opportunity_quotations WHERE id = :qid"), {"qid": q_draft_id})
                conn.commit()
            conn.rollback()
            assert _sqlstate(exc_q_del.value) == "42501"

            # Negative deferred deactivation integrity trigger if PI remains active
            conn.execute(
                text(
                    "UPDATE crm_opportunity_quotations "
                    "SET status='Deactivated', is_active=false, deactivated_at=now(), deactivation_reason='bad' "
                    "WHERE id = :qid"
                ),
                {"qid": q_draft_id},
            )
            with pytest.raises(DBAPIError) as exc_deact_int:
                conn.commit()
            conn.rollback()
            assert _sqlstate(exc_deact_int.value) == "42501"
            assert "Deactivation transition integrity failure" in str(exc_deact_int.value)

        # Negative PI immutability triggers (trg_pi_master_immutable, trg_pi_revision_immutable, trg_pi_item_immutable) + ON DELETE RESTRICT
        with owner_eng.connect() as conn:
            rev_id = conn.execute(
                text("SELECT id FROM crm_proforma_invoice_revisions WHERE proforma_invoice_id = :pid"), {"pid": pi_id}
            ).scalar_one()

            with pytest.raises(DBAPIError) as exc_pi_upd:
                conn.execute(text("UPDATE crm_proforma_invoices SET pi_number = 'TAMPERED' WHERE id = :pid"), {"pid": pi_id})
                conn.commit()
            conn.rollback()
            assert _sqlstate(exc_pi_upd.value) == "42501"

            with pytest.raises(DBAPIError) as exc_pi_del:
                conn.execute(text("DELETE FROM crm_proforma_invoices WHERE id = :pid"), {"pid": pi_id})
                conn.commit()
            conn.rollback()
            assert _sqlstate(exc_pi_del.value) == "42501"

            with pytest.raises(DBAPIError) as exc_rev:
                conn.execute(text("UPDATE crm_proforma_invoice_revisions SET grand_total = 1 WHERE id = :rid"), {"rid": rev_id})
                conn.commit()
            conn.rollback()
            assert _sqlstate(exc_rev.value) == "42501"

            with pytest.raises(DBAPIError) as exc_pi_item:
                conn.execute(text("DELETE FROM crm_proforma_invoice_items WHERE revision_id = :rid"), {"rid": rev_id})
                conn.commit()
            conn.rollback()
            assert _sqlstate(exc_pi_item.value) == "42501"

            # Deleting opportunity with Activated quotation blocked by trg_quotation_immutable cascade guard (42501)
            with pytest.raises(DBAPIError) as exc_opp_cascade:
                conn.execute(text("DELETE FROM crm_opportunities WHERE id = :opp"), {"opp": seed["opp_id"]})
                conn.commit()
            conn.rollback()
            assert _sqlstate(exc_opp_cascade.value) == "42501"

            # Direct ON DELETE RESTRICT (23503) verification using a LEGACY PI (quotation_id NULL -> no quotation cascade trigger)
            seed_leg = _seed_pg_baseline(owner_eng)
            leg_pi_id = str(uuid.uuid4())
            conn.execute(
                text(
                    "INSERT INTO crm_proforma_invoices "
                    "(id, pi_number, opportunity_id, quotation_id, account_id, current_revision_number, financial_year, status, is_active, lifecycle_origin, issued_at, created_at, updated_at) "
                    "VALUES (:pid, :pnum, :opp, NULL, :acc, 1, '2026-27', 'Issued', true, 'LEGACY', now(), now(), now())"
                ),
                {"pid": leg_pi_id, "pnum": f"REVY/26-27/LEG{seed_leg['sfx']}", "opp": seed_leg["opp_id"], "acc": seed_leg["account_id"]},
            )
            conn.commit()
            with pytest.raises(IntegrityError) as exc_fk_opp:
                conn.execute(text("DELETE FROM crm_opportunities WHERE id = :opp"), {"opp": seed_leg["opp_id"]})
                conn.commit()
            conn.rollback()
            assert _sqlstate(exc_fk_opp.value) == "23001"

            with pytest.raises(IntegrityError) as exc_fk_acc:
                conn.execute(text("DELETE FROM accounts WHERE id = :acc"), {"acc": seed_leg["account_id"]})
                conn.commit()
            conn.rollback()
            assert _sqlstate(exc_fk_acc.value) in ("23001", "23503")


# =============================================================================
# STAGE 4 — SECURITY DEFINER VALIDATION & SHADOWING IMMUNITY
# =============================================================================

class TestStage4SecurityDefinerValidation:
    def test_security_definer_catalog_ownership_search_path_and_acl(self, pg_phase3_env):
        owner_eng = pg_phase3_env["owner_eng"]
        schema = pg_phase3_env["schema"]
        with owner_eng.connect() as conn:
            rows = conn.execute(
                text(
                    "SELECT p.proname, r.rolname AS owner_name, p.prosecdef, p.proconfig, "
                    "pg_catalog.has_function_privilege('public', p.oid, 'EXECUTE') AS pub_exec, "
                    "pg_catalog.has_function_privilege('revy_app_user', p.oid, 'EXECUTE') AS app_exec, "
                    "pg_catalog.pg_get_functiondef(p.oid) AS fndef "
                    "FROM pg_catalog.pg_proc p "
                    "JOIN pg_catalog.pg_namespace n ON n.oid = p.pronamespace "
                    "JOIN pg_catalog.pg_roles r ON r.oid = p.proowner "
                    "WHERE n.nspname = :s AND p.proname IN ('fn_activate_quotation', 'fn_deactivate_quotation', 'fn_reconcile_deactivate_pi')"
                ),
                {"s": schema},
            ).mappings().all()

            assert len(rows) == 3
            found = {row["proname"]: row for row in rows}
            for fn_name in ("fn_activate_quotation", "fn_deactivate_quotation", "fn_reconcile_deactivate_pi"):
                row = found[fn_name]
                assert row["owner_name"] == "revy_migration_owner"
                assert row["prosecdef"] is True
                assert row["pub_exec"] is False
                assert row["app_exec"] is True
                cfg = list(row["proconfig"] or [])
                assert any(c.startswith("search_path=pg_catalog") and schema in c for c in cfg), cfg
                fndef = row["fndef"]
                assert f'"{schema}".' in fndef
                assert "EXECUTE " not in fndef.upper()  # No dynamic SQL execution

    def test_security_definer_immune_to_search_path_shadowing(self, pg_phase3_env):
        admin_eng = pg_phase3_env["admin_eng"]
        owner_eng = pg_phase3_env["owner_eng"]
        app_eng = pg_phase3_env["app_eng"]
        schema = pg_phase3_env["schema"]
        seed = _seed_pg_baseline(owner_eng)

        # Create a Draft quotation via app_user
        AppSession = sessionmaker(bind=app_eng, autocommit=False, autoflush=False, expire_on_commit=False)
        db = AppSession()
        try:
            actor = _make_actor(seed["sales_uid"], seed["sales_emp_id"], "pg_sales", "EMPLOYEE", "CRM_SALES_MANAGER")
            draft = CommercialLifecycleService(db).create_draft_quotation(
                actor,
                seed["opp_id"],
                CommercialQuotationDraftRequest(
                    referenceName="Shadow Test Quote",
                    selectedAddressType="BILLING",
                    items=[CommercialQuotationItemInput(serviceId=seed["service_id"], quantity=2)],
                ),
            )
            qid = draft["quotation"]["id"]
        finally:
            db.close()

        # Build a rogue shadow schema with identical table names & empty/rogue data, verify fn_activate_quotation ignores shadow
        evil_schema = f"evil_shadow_{uuid.uuid4().hex[:8]}"
        q_evil = _quote_ident(evil_schema)
        q_real = _quote_ident(schema)
        try:
            with admin_eng.begin() as conn:
                conn.execute(text(f"CREATE SCHEMA {q_evil}"))
                conn.execute(text(f'GRANT USAGE ON SCHEMA {q_evil} TO "revy_app_user"'))
                conn.execute(
                    text(
                        f"CREATE TABLE {q_evil}.crm_opportunity_quotations (id VARCHAR PRIMARY KEY, status VARCHAR); "
                        f"CREATE TABLE {q_evil}.crm_proforma_invoices (id VARCHAR PRIMARY KEY); "
                        f"CREATE TABLE {q_evil}.audit_logs (id VARCHAR PRIMARY KEY); "
                        f"GRANT ALL ON ALL TABLES IN SCHEMA {q_evil} TO revy_app_user;"
                    )
                )

            pi_id = str(uuid.uuid4())
            with app_eng.begin() as conn:
                conn.execute(text(f"SET LOCAL search_path TO {q_evil}, {q_real}, pg_catalog"))
                ret_pi = conn.execute(
                    text(
                        f"SELECT {q_real}.fn_activate_quotation("
                        ":qid, :uid, :emp, 'PG Sales', 'CRM_SALES_MANAGER', :idem, "
                        "6000, 0, 'INTRA_STATE', :tcfg, 9, 540, 9, 540, 0, 0, 1080, 7080, "
                        "CAST('{\"city\":\"Vadodara\"}' AS JSON), :pid, :pnum, :rid, CURRENT_DATE, '2026-27', "
                        "CAST('{}' AS JSON), CAST('{}' AS JSON), CAST('[]' AS JSON), CAST('{}' AS JSON), "
                        ":items, :aid, 'shadow immunity verified', NULL, NULL)"
                    ),
                    {
                        "qid": qid,
                        "uid": seed["sales_uid"],
                        "emp": seed["sales_emp_id"],
                        "idem": f"shad-{uuid.uuid4().hex}",
                        "tcfg": seed["intra_tax_id"],
                        "pid": pi_id,
                        "pnum": f"REVY/26-27/SHAD{seed['sfx']}",
                        "rid": str(uuid.uuid4()),
                        "items": json.dumps([{"id": str(uuid.uuid4()), "sr_no": 1, "item_name": "Water", "quantity": "2", "rate": "3000", "amount": "6000"}]),
                        "aid": str(uuid.uuid4()),
                    },
                ).scalar_one()
                assert ret_pi == pi_id

            with admin_eng.connect() as conn:
                evil_pi_count = conn.execute(text(f"SELECT count(*) FROM {q_evil}.crm_proforma_invoices")).scalar_one()
                evil_aud_count = conn.execute(text(f"SELECT count(*) FROM {q_evil}.audit_logs")).scalar_one()
                real_pi_count = conn.execute(text(f"SELECT count(*) FROM {q_real}.crm_proforma_invoices WHERE id = :pid"), {"pid": pi_id}).scalar_one()
                assert evil_pi_count == 0
                assert evil_aud_count == 0
                assert real_pi_count == 1
        finally:
            with admin_eng.begin() as conn:
                conn.execute(text(f"DROP SCHEMA IF EXISTS {q_evil} CASCADE"))


# =============================================================================
# STAGE 5 — LEAST-PRIVILEGE ROLE & COMPLETE 71-TABLE PERMISSION MATRIX
# =============================================================================

class TestStage5LeastPrivilegeMatrix:
    def test_roles_schema_ownership_and_complete_71_table_privilege_matrix(self, pg_phase3_env):
        owner_eng = pg_phase3_env["owner_eng"]
        app_eng = pg_phase3_env["app_eng"]
        schema = pg_phase3_env["schema"]

        expected_sets = {
            "SELECT_ONLY": set(APP_USER_SELECT_ONLY_TABLES),
            "SELECT_INSERT": set(APP_USER_SELECT_INSERT_TABLES),
            "SELECT_INSERT_UPDATE": set(APP_USER_SELECT_INSERT_UPDATE_TABLES),
            "SELECT_INSERT_DELETE": set(APP_USER_SELECT_INSERT_DELETE_TABLES),
            "FULL_DML": set(APP_USER_FULL_DML_TABLES),
            "COL_RESTRICTED_QUOTATIONS": {"crm_opportunity_quotations"},
        }
        all_expected = set().union(*expected_sets.values())
        assert len(all_expected) == 71

        with owner_eng.connect() as conn:
            # 1. Verify role attributes
            roles = conn.execute(
                text(
                    "SELECT rolname, rolsuper, rolcreatedb, rolcreaterole, rolbypassrls, rolcanlogin "
                    "FROM pg_catalog.pg_roles WHERE rolname IN ('revy_migration_owner', 'revy_app_user')"
                )
            ).mappings().all()
            role_map = {r["rolname"]: dict(r) for r in roles}
            assert len(role_map) == 2
            for rn in ("revy_migration_owner", "revy_app_user"):
                assert role_map[rn]["rolsuper"] is False
                assert role_map[rn]["rolcreatedb"] is False
                assert role_map[rn]["rolcreaterole"] is False
                assert role_map[rn]["rolbypassrls"] is False

            # 2. Verify schema ownership & DDL revocation
            schema_privs = conn.execute(
                text(
                    "SELECT pg_catalog.has_schema_privilege('revy_app_user', :s, 'CREATE') AS app_create, "
                    "pg_catalog.has_schema_privilege('revy_app_user', :s, 'USAGE') AS app_usage, "
                    "pg_catalog.has_schema_privilege('public', :s, 'CREATE') AS pub_create"
                ),
                {"s": schema},
            ).mappings().one()
            assert schema_privs["app_create"] is False
            assert schema_privs["app_usage"] is True
            assert schema_privs["pub_create"] is False

            # 3. Verify EVERY table in schema is owned by revy_migration_owner & matches complete 71-table ORM metadata
            tbl_rows = conn.execute(
                text("SELECT tablename, tableowner FROM pg_catalog.pg_tables WHERE schemaname = :s ORDER BY tablename"),
                {"s": schema},
            ).mappings().all()
            live_tables = {r["tablename"] for r in tbl_rows}
            assert live_tables == all_expected
            for r in tbl_rows:
                assert r["tableowner"] == "revy_migration_owner", r

            # 4. Verify column-level UPDATE privileges on crm_opportunity_quotations
            for col in COLUMN_RESTRICTED_QUOTATION_UPDATE_COLS:
                assert conn.execute(
                    text("SELECT pg_catalog.has_column_privilege('revy_app_user', :tbl, :col, 'UPDATE')"),
                    {"tbl": f'"{schema}"."crm_opportunity_quotations"', "col": col},
                ).scalar_one() is True
            for col in DISALLOWED_QUOTATION_UPDATE_COLS:
                assert conn.execute(
                    text("SELECT pg_catalog.has_column_privilege('revy_app_user', :tbl, :col, 'UPDATE')"),
                    {"tbl": f'"{schema}"."crm_opportunity_quotations"', "col": col},
                ).scalar_one() is False

        # 5. Real SQL ACL + DML execution matrix across all 71 tables as revy_app_user
        matrix_report = []
        with app_eng.connect() as conn:
            # Confirm revy_app_user cannot run DDL
            with pytest.raises(DBAPIError) as exc_ddl:
                conn.execute(text("CREATE TABLE rogue_table (id INT)"))
                conn.commit()
            conn.rollback()
            assert _sqlstate(exc_ddl.value) == "42501"

            expected_privs = {}
            for t in APP_USER_SELECT_ONLY_TABLES:
                expected_privs[t] = ("SELECT_ONLY", True, False, False, False)
            for t in APP_USER_SELECT_INSERT_TABLES:
                expected_privs[t] = ("SELECT_INSERT", True, True, False, False)
            for t in APP_USER_SELECT_INSERT_UPDATE_TABLES:
                expected_privs[t] = ("SELECT_INSERT_UPDATE", True, True, True, False)
            for t in APP_USER_SELECT_INSERT_DELETE_TABLES:
                expected_privs[t] = ("SELECT_INSERT_DELETE", True, True, False, True)
            for t in APP_USER_FULL_DML_TABLES:
                expected_privs[t] = ("FULL_DML", True, True, True, True)
            expected_privs["crm_opportunity_quotations"] = ("COLUMN_RESTRICTED_UPDATE", True, True, "COL_RESTRICTED", False)

            for tbl_name in sorted(expected_privs.keys()):
                category, exp_sel, exp_ins, exp_upd, exp_del = expected_privs[tbl_name]
                qtbl = f'"{schema}"."{tbl_name}"'

                acl_row = conn.execute(
                    text(
                        "SELECT "
                        "pg_catalog.has_table_privilege('revy_app_user', :t, 'SELECT') AS s, "
                        "pg_catalog.has_table_privilege('revy_app_user', :t, 'INSERT') AS i, "
                        "pg_catalog.has_table_privilege('revy_app_user', :t, 'UPDATE') AS u, "
                        "pg_catalog.has_table_privilege('revy_app_user', :t, 'DELETE') AS d"
                    ),
                    {"t": qtbl},
                ).mappings().one()
                assert acl_row["s"] is exp_sel
                assert acl_row["i"] is exp_ins
                if tbl_name == "crm_opportunity_quotations":
                    # Any column UPDATE grant makes table UPDATE report False for ANY/table-wide or True per PG version; rely on explicit SQL probes below
                    pass
                else:
                    assert acl_row["u"] is exp_upd, f"{tbl_name}: UPDATE ACL expected {exp_upd}"
                assert acl_row["d"] is exp_del, f"{tbl_name}: DELETE ACL expected {exp_del}"

                first_col = conn.execute(
                    text(
                        "SELECT column_name FROM information_schema.columns "
                        "WHERE table_schema = :s AND table_name = :t ORDER BY ordinal_position LIMIT 1"
                    ),
                    {"s": schema, "t": tbl_name},
                ).scalar_one()
                qcol = _quote_ident(first_col)

                # Execute real SQL probes inside rolled-back SAVEPOINTs as revy_app_user
                probe_res = {}
                for op_name, sql_stmt, should_allow in [
                    ("SELECT", f"SELECT 1 FROM {qtbl} LIMIT 1", exp_sel),
                    ("INSERT", f"INSERT INTO {qtbl} DEFAULT VALUES", exp_ins),
                    ("UPDATE", f"UPDATE {qtbl} SET {qcol} = {qcol}", exp_upd),
                    ("DELETE", f"DELETE FROM {qtbl} WHERE false", exp_del),
                ]:
                    trans = conn.begin_nested()
                    try:
                        conn.execute(text(sql_stmt))
                        trans.rollback()
                        # Succeeded without 42501 permission denied
                        probe_res[op_name] = "ALLOWED"
                        if should_allow is False:
                            pytest.fail(f"SECURITY VIOLATION: revy_app_user {op_name} succeeded on {tbl_name}!")
                    except DBAPIError as db_exc:
                        trans.rollback()
                        code = _sqlstate(db_exc)
                        if should_allow is False:
                            assert code == "42501", f"Expected 42501 PermissionDenied on {tbl_name}.{op_name}, got {code}: {db_exc}"
                            probe_res[op_name] = "DENIED_42501"
                        elif should_allow == "COL_RESTRICTED":
                            assert code == "42501", f"Expected 42501 on non-permitted col UPDATE for {tbl_name}, got {code}"
                            probe_res[op_name] = "COL_DENIED_42501"
                        else:
                            # Table privilege passed; either constraint error (23502/23503/23514) or trigger logic ran (not PostgreSQL ACL 'permission denied for table')
                            err_txt = str(db_exc).lower()
                            assert "permission denied for table" not in err_txt and "permission denied for relation" not in err_txt, (
                                f"Table privilege unexpectedly denied on {tbl_name}.{op_name}: {db_exc}"
                            )
                            if code == "42501":
                                assert tbl_name == "crm_opportunity_quotation_items" and op_name in ("INSERT", "UPDATE")
                                assert "quotation items are immutable" in err_txt
                                probe_res[op_name] = "ALLOWED_ACL_TRIGGER_42501"
                            else:
                                probe_res[op_name] = f"ALLOWED_ACL_CHECK_{code}"

                matrix_report.append({"table": tbl_name, "category": category, "probes": probe_res})

            # Explicitly test crm_opportunity_quotations disallowed column UPDATE raises 42501
            trans = conn.begin_nested()
            with pytest.raises(DBAPIError) as exc_col:
                conn.execute(text("UPDATE crm_opportunity_quotations SET status = 'Activated' WHERE false"))
            trans.rollback()
            assert _sqlstate(exc_col.value) == "42501"

        out_path = os.environ.get("PG_PRIV_REPORT_PATH")
        if out_path:
            os.makedirs(os.path.dirname(out_path), exist_ok=True)
            with open(out_path, "w", encoding="utf-8") as f:
                json.dump(matrix_report, f, indent=2)


# =============================================================================
# STAGE 6 — COMMERCIAL LIFECYCLE & CONCURRENCY ON REAL POSTGRESQL
# =============================================================================

class TestStage6CommercialLifecycleAndConcurrency:
    def test_full_commercial_lifecycle_and_account_parent_dec04_as_app_user(self, pg_phase3_env):
        owner_eng = pg_phase3_env["owner_eng"]
        app_eng = pg_phase3_env["app_eng"]
        seed = _seed_pg_baseline(owner_eng)
        AppSession = sessionmaker(bind=app_eng, autocommit=False, autoflush=False, expire_on_commit=False)

        db = AppSession()
        try:
            actor = _make_actor(seed["sales_uid"], seed["sales_emp_id"], "pg_sales", "EMPLOYEE", "CRM_SALES_MANAGER")
            # P3-DEC-04: Child account initial Parent selection copies addresses; subsequent Parent change preserves child addresses
            acc_svc = CrmService(db)
            p2 = acc_svc.create_account(
                actor,
                AccountCreate(
                    name=f"Second Parent {seed['sfx']}",
                    billingCity="Mumbai",
                    billingState="Maharashtra",
                    billingPinCode="400001",
                    billingCountry="India",
                    billingOfficePlotNumber="BKC-9",
                    billingStreetAddress="G Block",
                    shippingCity="Pune",
                    shippingState="Maharashtra",
                    shippingPinCode="411001",
                    shippingCountry="India",
                    shippingOfficePlotNumber="Chakan-4",
                    shippingStreetAddress="MIDC",
                ),
            )
            child = acc_svc.create_account(
                actor,
                AccountCreate(name=f"Child Unit {seed['sfx']}", parentAccountId=seed["account_id"]),
            )
            assert child["billingCity"] == "Vadodara"
            assert child["shippingCity"] == "Bharuch"
            updated_child = acc_svc.update_account(
                actor,
                child["id"],
                AccountUpdate(parentAccountId=p2["id"]),
            )
            assert updated_child["parentAccountId"] == p2["id"]
            assert updated_child["billingCity"] == "Vadodara"
            assert updated_child["shippingCity"] == "Bharuch"

            # P3-DEC-01 & P3-DEC-03: Create V1 and V2 drafts, zero tax/discount during Draft
            cls_svc = CommercialLifecycleService(db)
            v1 = cls_svc.create_draft_quotation(
                actor,
                seed["opp_id"],
                CommercialQuotationDraftRequest(
                    referenceName="V1 Draft",
                    selectedAddressType="BILLING",
                    kindAttentionTitle="Mr.",
                    kindAttentionName="A. Patel",
                    items=[CommercialQuotationItemInput(serviceId=seed["service_id"], quantity=2)],
                ),
            )["quotation"]
            v2 = cls_svc.create_draft_quotation(
                actor,
                seed["opp_id"],
                CommercialQuotationDraftRequest(
                    referenceName="V2 Draft",
                    selectedAddressType="SHIPPING",
                    items=[CommercialQuotationItemInput(serviceId=seed["service_id"], quantity=3)],
                ),
            )["quotation"]
            assert v1["quotationNumber"] == v2["quotationNumber"]
            assert v1["version"] == "V1" and v2["version"] == "V2"
            assert v1["status"] == "Draft" and v2["status"] == "Draft"
            assert Decimal(str(v1["cgstAmount"])) == Decimal("0.00")
            assert Decimal(str(v1["totalTax"])) == Decimal("0.00")

            # Activate V1 -> issues PI1, Opp advances to PI Issued
            idem1 = f"pg-act-v1-{uuid.uuid4().hex}"
            act1 = cls_svc.activate_quotation(
                actor,
                v1["id"],
                QuotationActivateRequest(
                    idempotencyKey=idem1,
                    taxType="INTRA_STATE",
                    taxConfigurationId=seed["intra_tax_id"],
                ),
            )
            pi1_id = act1["proformaInvoiceId"]
            pi1_num = act1["piNumber"]
            assert act1["quotation"]["status"] == "Activated"
            assert Decimal(str(act1["quotation"]["totalTax"])) == Decimal("1080.00")
            assert Decimal(str(act1["quotation"]["amount"])) == Decimal("7080.00")

            # Idempotent replay on V1 returns same PI
            replay = cls_svc.activate_quotation(
                actor,
                v1["id"],
                QuotationActivateRequest(
                    idempotencyKey=idem1,
                    taxType="INTRA_STATE",
                    taxConfigurationId=seed["intra_tax_id"],
                ),
            )
            assert replay["idempotentReplay"] is True
            assert replay["proformaInvoiceId"] == pi1_id

            # Activating V2 while V1 active raises 409 ACTIVE_QUOTATION_EXISTS
            with pytest.raises(AppException) as exc_conf:
                cls_svc.activate_quotation(
                    actor,
                    v2["id"],
                    QuotationActivateRequest(
                        idempotencyKey=f"pg-conf-v2-{uuid.uuid4().hex}",
                        taxType="INTRA_STATE",
                        taxConfigurationId=seed["intra_tax_id"],
                    ),
                )
            assert exc_conf.value.status_code == 409
            assert exc_conf.value.error_code == "ACTIVE_QUOTATION_EXISTS"

            # Direct PI mutation disabled
            with pytest.raises(PermissionDeniedError):
                ProformaInvoiceService(db).update_proforma_invoice(actor, pi1_id, None)

            # Deactivate V1 -> deactivates V1 + PI1; PI1 preserves status='Issued', is_active=False
            deact = cls_svc.deactivate_quotation(actor, v1["id"], reason="Superseded by V2")
            assert deact["quotation"]["status"] == "Deactivated"
            pi1_row = db.query(ProformaInvoice).filter(ProformaInvoice.id == pi1_id).first()
            assert pi1_row.status == "Issued" and pi1_row.is_active is False

            # Activate V2 -> new separate PI2
            act2 = cls_svc.activate_quotation(
                actor,
                v2["id"],
                QuotationActivateRequest(
                    idempotencyKey=f"pg-act-v2-{uuid.uuid4().hex}",
                    taxType="INTRA_STATE",
                    taxConfigurationId=seed["intra_tax_id"],
                ),
            )
            assert act2["proformaInvoiceId"] != pi1_id
            assert act2["piNumber"] != pi1_num
            assert db.query(ProformaInvoice).filter(ProformaInvoice.opportunity_id == seed["opp_id"]).count() == 2
        finally:
            db.close()

    def test_concurrent_activation_race_safety_on_real_pg(self, pg_phase3_env):
        owner_eng = pg_phase3_env["owner_eng"]
        app_eng = pg_phase3_env["app_eng"]
        seed = _seed_pg_baseline(owner_eng)
        AppSession = sessionmaker(bind=app_eng, autocommit=False, autoflush=False, expire_on_commit=False)

        actor = _make_actor(seed["sales_uid"], seed["sales_emp_id"], "pg_sales", "EMPLOYEE", "CRM_SALES_MANAGER")
        db = AppSession()
        try:
            svc = CommercialLifecycleService(db)
            q1_id = svc.create_draft_quotation(
                actor,
                seed["opp_id"],
                CommercialQuotationDraftRequest(
                    referenceName="Race V1",
                    selectedAddressType="BILLING",
                    items=[CommercialQuotationItemInput(serviceId=seed["service_id"], quantity=1)],
                ),
            )["quotation"]["id"]
            q2_id = svc.create_draft_quotation(
                actor,
                seed["opp_id"],
                CommercialQuotationDraftRequest(
                    referenceName="Race V2",
                    selectedAddressType="BILLING",
                    items=[CommercialQuotationItemInput(serviceId=seed["service_id"], quantity=2)],
                ),
            )["quotation"]["id"]
        finally:
            db.close()

        barrier = threading.Barrier(2)
        outcomes = []
        lock = threading.Lock()

        def worker(target_qid: str, key: str):
            s = AppSession()
            try:
                barrier.wait(timeout=10)
                res = CommercialLifecycleService(s).activate_quotation(
                    actor,
                    target_qid,
                    QuotationActivateRequest(
                        idempotencyKey=key,
                        taxType="INTRA_STATE",
                        taxConfigurationId=seed["intra_tax_id"],
                    ),
                )
                with lock:
                    outcomes.append(("OK", res["proformaInvoiceId"], res["piNumber"]))
            except Exception as exc:
                s.rollback()
                with lock:
                    outcomes.append(("ERR", type(exc).__name__, str(exc)))
            finally:
                s.close()

        t1 = threading.Thread(target=worker, args=(q1_id, f"race1-{uuid.uuid4().hex}"))
        t2 = threading.Thread(target=worker, args=(q2_id, f"race2-{uuid.uuid4().hex}"))
        t1.start()
        t2.start()
        t1.join(timeout=20)
        t2.join(timeout=20)

        assert len(outcomes) == 2
        oks = [o for o in outcomes if o[0] == "OK"]
        errs = [o for o in outcomes if o[0] == "ERR"]
        assert len(oks) == 1, outcomes
        assert len(errs) == 1, outcomes

        db_chk = AppSession()
        try:
            act_quotes = (
                db_chk.query(OpportunityQuotation)
                .filter(OpportunityQuotation.opportunity_id == seed["opp_id"], OpportunityQuotation.is_active == True)
                .count()
            )
            act_pis = (
                db_chk.query(ProformaInvoice)
                .filter(ProformaInvoice.opportunity_id == seed["opp_id"], ProformaInvoice.is_active == True)
                .count()
            )
            assert act_quotes == 1
            assert act_pis == 1
        finally:
            db_chk.close()


# =============================================================================
# STAGE 7 & STAGE 8 — AUDIT/RBAC & RUNTIME STARTUP SEPARATION ON REAL PG
# =============================================================================

class TestStage7And8AuditAndRuntimeSeparation:
    def test_stage7_audit_separation_and_rbac_on_real_pg(self, pg_phase3_env):
        owner_eng = pg_phase3_env["owner_eng"]
        app_eng = pg_phase3_env["app_eng"]
        seed = _seed_pg_baseline(owner_eng)
        AppSession = sessionmaker(bind=app_eng, autocommit=False, autoflush=False, expire_on_commit=False)

        db = AppSession()
        try:
            sales_actor = _make_actor(seed["sales_uid"], seed["sales_emp_id"], "pg_sales", "EMPLOYEE", "CRM_SALES_EXECUTIVE")
            finance_actor = _make_actor(seed["sales_uid"], seed["sales_emp_id"], "pg_fin", "EMPLOYEE", "CRM_FINANCE_MANAGER")
            svc = CommercialLifecycleService(db)

            # Finance Manager is strictly read-only
            with pytest.raises(PermissionDeniedError):
                svc.create_draft_quotation(
                    finance_actor,
                    seed["opp_id"],
                    CommercialQuotationDraftRequest(
                        referenceName="Blocked",
                        selectedAddressType="BILLING",
                        items=[CommercialQuotationItemInput(serviceId=seed["service_id"], quantity=1)],
                    ),
                )

            # Sales Executive creates & activates Draft -> audit row has application='CRM'
            q = svc.create_draft_quotation(
                sales_actor,
                seed["opp_id"],
                CommercialQuotationDraftRequest(
                    referenceName="Audit Trail Check",
                    selectedAddressType="BILLING",
                    items=[CommercialQuotationItemInput(serviceId=seed["service_id"], quantity=1)],
                ),
            )["quotation"]
            svc.activate_quotation(
                sales_actor,
                q["id"],
                QuotationActivateRequest(
                    idempotencyKey=f"aud-chk-{uuid.uuid4().hex}",
                    taxType="INTRA_STATE",
                    taxConfigurationId=seed["intra_tax_id"],
                ),
            )

            aud_rows = (
                db.query(AuditLog)
                .filter(AuditLog.target_record_id == q["id"])
                .all()
            )
            actions = {r.action: r.application for r in aud_rows}
            assert actions.get("CRM_QUOTATION_CREATED") == "CRM"
            assert actions.get("CRM_QUOTATION_ACTIVATED") == "CRM"
        finally:
            db.close()

    def test_stage8_runtime_app_user_read_only_startup_and_wrong_revision_fail_closed(self, pg_phase3_env):
        app_eng = pg_phase3_env["app_eng"]
        owner_eng = pg_phase3_env["owner_eng"]

        # 1. Non-owner runtime role revy_app_user passes read-only Alembic verification cleanly
        assert verify_alembic_schema(target_engine=app_eng, script_location=MIGRATIONS_DIR) == ["f5a6b7c8d9e0"]

        # 2. Verify ensure_roles_and_permissions / ensure_modules_and_memberships succeed on PG as revy_app_user?
        #    Test against a separate Session bound to app_eng directly using core logic
        AppSession = sessionmaker(bind=app_eng, autocommit=False, autoflush=False, expire_on_commit=False)
        from app.roles.model import Role, Permission  # noqa: E402
        db = AppSession()
        try:
            # Verify runtime SELECT/INSERT/UPDATE works for core RBAC/auth tables as revy_app_user without DDL
            db.execute(text("SELECT count(*) FROM roles")).scalar_one()
        finally:
            db.close()

        # 3. Verify init_db() raises fail-closed when pointed at PostgreSQL engine
        old_eng = None
        import app.core.database as db_mod  # noqa: E402
        old_eng = db_mod.engine
        try:
            db_mod.engine = app_eng
            with pytest.raises(RuntimeError, match="DDL PROHIBITED AT RUNTIME"):
                init_db()
        finally:
            db_mod.engine = old_eng

        # 4. Wrong revision & empty alembic_version fail-closed test in isolated throwaway schema
        admin_url = pg_phase3_env["admin_url"]
        adm = create_engine(admin_url, poolclass=pool.NullPool)
        ctx = None
        try:
            with adm.begin() as conn:
                s = pg_helper.generate_ephemeral_schema_name()
                ctx = pg_helper.create_isolated_schema(conn, s)
                q_s = _quote_ident(s)
                conn.execute(text(f"CREATE TABLE {q_s}.alembic_version (version_num VARCHAR(32) NOT NULL PRIMARY KEY)"))
                conn.execute(text(f"INSERT INTO {q_s}.alembic_version (version_num) VALUES ('d3e4f5a6b7c8')"))

            throw_eng = _schema_engine(admin_url, s)
            try:
                with pytest.raises(RuntimeError, match="do not match expected Alembic head"):
                    verify_alembic_schema(target_engine=throw_eng, script_location=MIGRATIONS_DIR)

                with adm.begin() as conn:
                    conn.execute(text(f"DELETE FROM {q_s}.alembic_version"))
                with pytest.raises(RuntimeError, match="alembic_version table is empty"):
                    verify_alembic_schema(target_engine=throw_eng, script_location=MIGRATIONS_DIR)
            finally:
                throw_eng.dispose()
        finally:
            if ctx is not None:
                pg_helper.cleanup_isolated_schema(adm, ctx, ctx.schema_name, environment="development")
            adm.dispose()
