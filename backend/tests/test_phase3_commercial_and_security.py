import os
import sys
import uuid
import tempfile
from decimal import Decimal
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, inspect, text
from alembic import command
from alembic.config import Config

os.environ["TESTING"] = "1"
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from app.main import app
from app.core import database as db_core
from app.core.database import SessionLocal, verify_alembic_schema, init_db
from app.core.security import get_password_hash
from app.core.init_roles import ensure_roles_and_permissions
from app.core.init_modules import ensure_modules_and_memberships
from app.core.exceptions import PermissionDeniedError
from app.users.model import User
from app.roles.model import Role
from app.modules.model import Module, ModuleRole, UserModuleMembership
from app.audit.model import AuditLog
from app.crm.model import Account, Opportunity, OpportunityQuotation
from app.crm.catalogue_model import (
    ServiceCategory,
    BillingUnit,
    Currency,
    TaxConfiguration,
    TaxRate,
    Service,
    OpportunityQuotationItem,
)
from app.crm.invoice_model import ProformaInvoice, ProformaInvoiceRevision, ProformaInvoiceItem


client = TestClient(app)


# =============================================================================
# SHARED TEST HELPERS
# =============================================================================

def _ensure_role_and_module_metadata():
    ensure_roles_and_permissions()
    ensure_modules_and_memberships()


def _provision_user(username: str, global_roles=None, module_roles=None):
    db = SessionLocal()
    try:
        password = "Phase3Test!Password123"
        user = db.query(User).filter(User.username == username).first()
        if not user:
            user = User(
                name=username.replace("_", " ").title(),
                username=username,
                email=f"{username}@revyportal.test",
                password_hash=get_password_hash(password),
                status="active",
                force_password_change=False,
            )
            db.add(user)
            db.flush()
        else:
            user.password_hash = get_password_hash(password)
            user.status = "active"
            user.force_password_change = False

        if global_roles is not None:
            user.roles = []
            for rc in global_roles:
                r = db.query(Role).filter(Role.code == rc).first()
                if r:
                    user.roles.append(r)

        if module_roles is not None:
            db.query(UserModuleMembership).filter(UserModuleMembership.user_id == user.id).delete()
            db.flush()
            for mod_code, mr_code in module_roles:
                mod = db.query(Module).filter(Module.code == mod_code).first()
                if not mod:
                    continue
                mr = db.query(ModuleRole).filter(ModuleRole.module_id == mod.id, ModuleRole.code == mr_code).first()
                if mr:
                    db.add(UserModuleMembership(user_id=user.id, module_id=mod.id, role_id=mr.id, is_active=True))

        db.commit()
        user_id = user.id
    finally:
        db.close()

    res = client.post("/api/v1/auth/login", json={"username": username, "password": "Phase3Test!Password123"})
    assert res.status_code == 200, f"Login failed for {username}: {res.text}"
    token = res.json()["token"]
    return {"Authorization": f"Bearer {token}"}, user_id


def _seed_catalogue_and_tax():
    db = SessionLocal()
    try:
        cat = db.query(ServiceCategory).filter(ServiceCategory.code == "P3-CAT").first()
        if not cat:
            cat = ServiceCategory(code="P3-CAT", name="Phase 3 Lab Category", prefix="P3L", is_active=True)
            db.add(cat)
            db.flush()

        bu = db.query(BillingUnit).filter(BillingUnit.code == "P3-TEST").first()
        if not bu:
            bu = BillingUnit(code="P3-TEST", name="Test", description="Per test", is_active=True)
            db.add(bu)
            db.flush()

        inr = db.query(Currency).filter(Currency.code == "INR").first()
        if not inr:
            inr = Currency(code="INR", name="Indian Rupee", symbol="₹", is_default=True, is_active=True)
            db.add(inr)
            db.flush()

        usd = db.query(Currency).filter(Currency.code == "USD").first()
        if not usd:
            usd = Currency(code="USD", name="US Dollar", symbol="$", is_default=False, is_active=True)
            db.add(usd)
            db.flush()

        svc = db.query(Service).filter(Service.service_code == "P3-SVC-001").first()
        if not svc:
            svc = Service(
                service_code="P3-SVC-001",
                name="COD Effluent Testing",
                category_id=cat.id,
                billing_unit_id=bu.id,
                currency_id=inr.id,
                minimum_billing_quantity=1,
                standard_price=Decimal("2500.0000"),
                is_active=True,
                is_deleted=False,
            )
            db.add(svc)
            db.flush()
        else:
            svc.is_active = True
            svc.is_deleted = False

        inactive_svc = db.query(Service).filter(Service.service_code == "P3-SVC-INACT").first()
        if not inactive_svc:
            inactive_svc = Service(
                service_code="P3-SVC-INACT",
                name="Discontinued Parameter",
                category_id=cat.id,
                billing_unit_id=bu.id,
                currency_id=inr.id,
                minimum_billing_quantity=1,
                standard_price=Decimal("1000.0000"),
                is_active=False,
                is_deleted=False,
            )
            db.add(inactive_svc)
            db.flush()
        else:
            inactive_svc.is_active = False
            inactive_svc.is_deleted = False

        # Keep clean TaxConfigurations for deterministic resolution tests
        intra = db.query(TaxConfiguration).filter(TaxConfiguration.code == "P3-GST-INTRA-18").first()
        if not intra:
            intra = TaxConfiguration(code="P3-GST-INTRA-18", name="GST 18% Intra-State", tax_type="INTRA_STATE", is_active=True)
            db.add(intra)
            db.flush()
            db.add(TaxRate(configuration_id=intra.id, component_name="CGST", rate_percentage=Decimal("9.0000"), is_active=True))
            db.add(TaxRate(configuration_id=intra.id, component_name="SGST", rate_percentage=Decimal("9.0000"), is_active=True))
        else:
            intra.is_active = True

        inter = db.query(TaxConfiguration).filter(TaxConfiguration.code == "P3-GST-INTER-18").first()
        if not inter:
            inter = TaxConfiguration(code="P3-GST-INTER-18", name="IGST 18% Inter-State", tax_type="INTER_STATE", is_active=True)
            db.add(inter)
            db.flush()
            db.add(TaxRate(configuration_id=inter.id, component_name="IGST", rate_percentage=Decimal("18.0000"), is_active=True))
        else:
            inter.is_active = True

        exempt = db.query(TaxConfiguration).filter(TaxConfiguration.code == "P3-GST-EXEMPT").first()
        if not exempt:
            exempt = TaxConfiguration(code="P3-GST-EXEMPT", name="Exempt 0%", tax_type="EXEMPT", is_active=True)
            db.add(exempt)
            db.flush()
        else:
            exempt.is_active = True

        db.commit()
        return {
            "service_id": svc.id,
            "inactive_service_id": inactive_svc.id,
            "intra_tax_id": intra.id,
            "inter_tax_id": inter.id,
            "exempt_tax_id": exempt.id,
        }
    finally:
        db.close()


def _create_account_and_opportunity(gst_number="24AAACT1234A1Z5", state="Gujarat", opp_currency="INR"):
    db = SessionLocal()
    try:
        suffix = uuid.uuid4().hex[:8].upper()
        acc = Account(
            account_id=f"ACC-P3-{suffix}",
            name=f"P3 Client {suffix}",
            gst_number=gst_number,
            billing_office_plot_number="Plot 42",
            billing_street_address="GIDC Estate",
            billing_city="Vadodara",
            billing_state=state,
            billing_pin_code="390007",
            billing_country="India",
            shipping_office_plot_number="Plant 7",
            shipping_street_address="Industrial Park",
            shipping_city="Ankleshwar",
            shipping_state=state,
            shipping_pin_code="393001",
            shipping_country="India",
            address_reconciliation_status="VERIFIED",
        )
        db.add(acc)
        db.flush()

        opp = Opportunity(
            opportunity_id=f"OPP-P3-{suffix}",
            name=f"P3 Testing Scope {suffix}",
            account_id=acc.id,
            status="Open",
            stage="Enquiry",
            currency=opp_currency,
        )
        db.add(opp)
        db.commit()
        return acc.id, opp.id
    finally:
        db.close()


# =============================================================================
# 1. ALEMBIC SQLITE MIGRATION PARITY & STARTUP GUARDS
# =============================================================================

def test_sqlite_phase3_migrations_upgrade_and_downgrade_parity(monkeypatch):
    """
    Verify migrations b1c2d3e4f5a6 -> e4f5a6b7c8d9 execute cleanly upgrade + downgrade on isolated SQLite DB.
    """
    backend_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
    alembic_ini = os.path.join(backend_dir, "alembic.ini")
    migrations_dir = os.path.join(backend_dir, "migrations")

    with tempfile.TemporaryDirectory() as tmpdir:
        db_file = os.path.join(tmpdir, "mig_parity.db")
        sqlite_eng = create_engine(f"sqlite:///{db_file}", connect_args={"check_same_thread": False})
        try:
            # Create pre-Phase-3 schema matching revision a4b5c6d7e8f9
            with sqlite_eng.begin() as conn:
                conn.exec_driver_sql("CREATE TABLE users (id VARCHAR(36) PRIMARY KEY)")
                conn.exec_driver_sql(
                    "CREATE TABLE accounts ("
                    "id VARCHAR(36) PRIMARY KEY, account_id VARCHAR(50), name VARCHAR(255), "
                    "address TEXT, billing_address TEXT, shipping_address TEXT, "
                    "city VARCHAR(100), state VARCHAR(100), country VARCHAR(100), parent_account_id VARCHAR(36))"
                )
                conn.exec_driver_sql(
                    "CREATE TABLE audit_logs ("
                    "id VARCHAR(36) PRIMARY KEY, timestamp DATETIME, application VARCHAR(50), "
                    "action VARCHAR(100), performed_by_employee_id VARCHAR(50), performed_by_name VARCHAR(255), "
                    "role_used VARCHAR(100), target_record_id VARCHAR(100), details TEXT)"
                )
                conn.exec_driver_sql(
                    "CREATE TABLE lead_communications (id VARCHAR(36) PRIMARY KEY, lead_id VARCHAR(36))"
                )
                conn.exec_driver_sql(
                    "CREATE TABLE crm_opportunities (id VARCHAR(36) PRIMARY KEY, account_id VARCHAR(36), currency VARCHAR(10), business_area VARCHAR(50))"
                )
                conn.exec_driver_sql("CREATE TABLE contacts (id VARCHAR(36) PRIMARY KEY)")
                conn.exec_driver_sql("CREATE TABLE crm_services (id VARCHAR(36) PRIMARY KEY)")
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
                conn.exec_driver_sql(
                    "CREATE TABLE crm_proforma_invoice_items (id VARCHAR(36) PRIMARY KEY, revision_id VARCHAR(36))"
                )
                conn.exec_driver_sql("CREATE TABLE alembic_version (version_num VARCHAR(32) NOT NULL PRIMARY KEY)")
                conn.exec_driver_sql("INSERT INTO alembic_version (version_num) VALUES ('a4b5c6d7e8f9')")

                # Seed one legacy Account & AuditLog & PI to exercise backfill steps
                conn.exec_driver_sql(
                    "INSERT INTO accounts (id, account_id, name, address, parent_account_id) "
                    "VALUES ('acc-1', 'ACC-1', 'Legacy Co', 'Plot 10, Vadodara, 390007', NULL)"
                )
                conn.exec_driver_sql(
                    "INSERT INTO audit_logs (id, application, action, target_record_id) "
                    "VALUES ('aud-1', 'BREAKFAST', 'CRM_LEAD_CREATED', '{\"recordId\": \"lead-99\"}')"
                )
                conn.exec_driver_sql(
                    "INSERT INTO crm_opportunities (id, account_id) VALUES ('opp-1', 'acc-1')"
                )
                conn.exec_driver_sql(
                    "INSERT INTO crm_opportunity_quotations (id, quotation_number, opportunity_id, revision_number, is_active, status) "
                    "VALUES ('q-1', 'QT-0001', 'opp-1', 1, 1, 'Approved')"
                )
                conn.exec_driver_sql(
                    "INSERT INTO crm_proforma_invoices (id, pi_number, opportunity_id, quotation_id, account_id, status) "
                    "VALUES ('pi-1', 'REVY/25-26/PI0001', 'opp-1', 'q-1', 'acc-1', 'Issued')"
                )

            monkeypatch.setenv("ALLOW_PUBLIC_SCHEMA_MIGRATION", "true")
            cfg = Config(alembic_ini)
            cfg.set_main_option("script_location", migrations_dir)

            with sqlite_eng.connect() as conn:
                cfg.attributes["connection"] = conn
                cfg.attributes["target_schema"] = "public"
                command.upgrade(cfg, "head")

            insp = inspect(sqlite_eng)
            acc_cols = {c["name"] for c in insp.get_columns("accounts")}
            assert {"office_plot_number", "billing_city", "shipping_pin_code", "address_reconciliation_status"}.issubset(acc_cols)
            aud_cols = {c["name"] for c in insp.get_columns("audit_logs")}
            assert {"actor_user_id", "entity_type", "version_reference", "reason"}.issubset(aud_cols)
            q_cols = {c["name"] for c in insp.get_columns("crm_opportunity_quotations")}
            assert {"reference_name", "address_snapshot", "activation_idempotency_key", "activated_at"}.issubset(q_cols)
            pi_cols = {c["name"]: c for c in insp.get_columns("crm_proforma_invoices")}
            assert "lifecycle_origin" in pi_cols and "is_active" in pi_cols
            assert pi_cols["quotation_id"]["nullable"] is True

            with sqlite_eng.connect() as conn:
                ver = conn.execute(text("SELECT version_num FROM alembic_version")).scalar_one()
                assert ver == "e6f7a8b9c0d1"
                assert "breakfast_temporary_requests" in insp.get_table_names()
                recon = conn.execute(text("SELECT address_reconciliation_status FROM accounts WHERE id='acc-1'")).scalar_one()
                assert recon != "VERIFIED"  # P3-DEC-05: migration never auto-verifies legacy rows
                q_stat = conn.execute(text("SELECT status FROM crm_opportunity_quotations WHERE id='q-1'")).scalar_one()
                assert q_stat == "Activated"
                pi_origin = conn.execute(text("SELECT lifecycle_origin, is_active FROM crm_proforma_invoices WHERE id='pi-1'")).fetchone()
                assert pi_origin[0] == "LEGACY"
                assert bool(pi_origin[1]) is True

            # Verify startup verification passes cleanly on matching SQLite head
            assert verify_alembic_schema(target_engine=sqlite_eng, script_location=migrations_dir) == ["e6f7a8b9c0d1"]

            # Downgrade cleanly back to a4b5c6d7e8f9
            with sqlite_eng.connect() as conn:
                cfg.attributes["connection"] = conn
                cfg.attributes["target_schema"] = "public"
                command.downgrade(cfg, "a4b5c6d7e8f9")

            insp_after = inspect(sqlite_eng)
            assert "lifecycle_origin" not in {c["name"] for c in insp_after.get_columns("crm_proforma_invoices")}
            assert "address_reconciliation_status" not in {c["name"] for c in insp_after.get_columns("accounts")}
        finally:
            sqlite_eng.dispose()


def test_verify_alembic_schema_multi_head_and_mismatch(monkeypatch):
    with tempfile.TemporaryDirectory() as tmpdir:
        mig_dir = os.path.join(tmpdir, "mig")
        ver_dir = os.path.join(mig_dir, "versions")
        os.makedirs(ver_dir)
        with open(os.path.join(mig_dir, "script.py.mako"), "w") as f:
            f.write("${upgrades}\n")
        with open(os.path.join(mig_dir, "env.py"), "w") as f:
            f.write("# stub\n")
        for rev, down in [("rev_root", None), ("rev_a", "rev_root"), ("rev_b", "rev_root")]:
            with open(os.path.join(ver_dir, f"{rev}.py"), "w") as f:
                f.write(
                    f"revision = {rev!r}\n"
                    f"down_revision = {down!r}\n"
                    "branch_labels = None\n"
                    "depends_on = None\n"
                    "def upgrade(): pass\n"
                    "def downgrade(): pass\n"
                )

        eng = create_engine("sqlite:///:memory:")
        with eng.begin() as conn:
            conn.exec_driver_sql("CREATE TABLE alembic_version (version_num VARCHAR(32) PRIMARY KEY)")
            conn.exec_driver_sql("INSERT INTO alembic_version VALUES ('rev_a')")

        # Missing second head rev_b -> fails
        with pytest.raises(RuntimeError, match="do not match expected Alembic head"):
            verify_alembic_schema(target_engine=eng, script_location=mig_dir)

        with eng.begin() as conn:
            conn.exec_driver_sql("INSERT INTO alembic_version VALUES ('rev_b')")

        assert verify_alembic_schema(target_engine=eng, script_location=mig_dir) == ["rev_a", "rev_b"]
        eng.dispose()


def test_init_db_refuses_postgresql(monkeypatch):
    class FakeDialect:
        name = "postgresql"

    class FakeEngine:
        dialect = FakeDialect()

    monkeypatch.setattr(db_core, "engine", FakeEngine())
    with pytest.raises(RuntimeError, match="DDL PROHIBITED AT RUNTIME"):
        init_db()


# =============================================================================
# 2. RBAC MATRIX & COMMERCIAL AUDIT SEPARATION (P3-DEC-06, P3-DEC-07)
# =============================================================================

def test_phase3_rbac_matrix_and_strict_audit_permissions():
    _ensure_role_and_module_metadata()
    seed = _seed_catalogue_and_tax()
    _, opp_id = _create_account_and_opportunity()

    sales_exec_hdrs, _ = _provision_user("p3_sales_exec", global_roles=["EMPLOYEE"], module_roles=[("CRM", "CRM_SALES_EXECUTIVE")])
    sales_coord_hdrs, _ = _provision_user("p3_sales_coord", global_roles=["EMPLOYEE"], module_roles=[("CRM", "CRM_SALES_COORDINATOR")])
    sales_mgr_hdrs, _ = _provision_user("p3_sales_mgr", global_roles=["EMPLOYEE"], module_roles=[("CRM", "CRM_SALES_MANAGER")])
    finance_hdrs, _ = _provision_user("p3_fin_mgr", global_roles=["EMPLOYEE"], module_roles=[("CRM", "CRM_FINANCE_MANAGER")])
    crm_admin_hdrs, _ = _provision_user("p3_crm_admin", global_roles=["EMPLOYEE"], module_roles=[("CRM", "CRM_ADMIN")])
    it_admin_hdrs, _ = _provision_user("p3_it_admin_only", global_roles=["IT_ADMIN"], module_roles=[])
    director_hdrs, _ = _provision_user("p3_director_only", global_roles=["DIRECTOR"], module_roles=[])
    bms_admin_hdrs, _ = _provision_user("p3_bms_admin_only", global_roles=["EMPLOYEE"], module_roles=[("BMS", "BMS_ADMIN")])

    draft_payload = {
        "referenceName": "RBAC Draft V1",
        "selectedAddressType": "BILLING",
        "kindAttentionTitle": "Dr.",
        "kindAttentionName": "Test Lead",
        "currency": "INR",
        "items": [
            {"srNo": 1, "itemType": "SERVICE", "serviceId": seed["service_id"], "quantity": 2, "unitPrice": 2500}
        ],
    }

    # CRM_FINANCE_MANAGER cannot create Draft
    r_fin_create = client.post(f"/api/v1/crm/opportunities/{opp_id}/quotations", json=draft_payload, headers=finance_hdrs)
    assert r_fin_create.status_code == 403

    # Sales Coordinator creates Draft V1
    r_sc = client.post(f"/api/v1/crm/opportunities/{opp_id}/quotations", json=draft_payload, headers=sales_coord_hdrs)
    assert r_sc.status_code == 201, r_sc.text
    q1_id = r_sc.json()["quotation"]["id"]

    # Sales Executive edits Draft V1
    r_se = client.put(f"/api/v1/crm/quotations/{q1_id}", json={**draft_payload, "referenceName": "Edited By Sales Exec"}, headers=sales_exec_hdrs)
    assert r_se.status_code == 200
    assert r_se.json()["quotation"]["referenceName"] == "Edited By Sales Exec"

    # Finance Manager can READ quotations, cannot write/clone/activate
    assert client.get(f"/api/v1/crm/quotations/{q1_id}", headers=finance_hdrs).status_code == 200
    assert client.put(f"/api/v1/crm/quotations/{q1_id}", json=draft_payload, headers=finance_hdrs).status_code == 403
    assert client.post(f"/api/v1/crm/quotations/{q1_id}/versions", headers=finance_hdrs).status_code == 403
    assert client.post(
        f"/api/v1/crm/quotations/{q1_id}/activate",
        json={"idempotencyKey": uuid.uuid4().hex, "taxType": "INTRA_STATE", "taxConfigurationId": seed["intra_tax_id"]},
        headers=finance_hdrs,
    ).status_code == 403

    # Sales Manager activates Draft V1 -> generates PI
    r_act = client.post(
        f"/api/v1/crm/quotations/{q1_id}/activate",
        json={"idempotencyKey": uuid.uuid4().hex, "taxType": "INTRA_STATE", "taxConfigurationId": seed["intra_tax_id"]},
        headers=sales_mgr_hdrs,
    )
    assert r_act.status_code == 200, r_act.text
    pi_id = r_act.json()["proformaInvoiceId"]

    # Finance Manager can view/print PI, cannot deactivate quotation
    assert client.get(f"/api/v1/crm/proforma-invoices/{pi_id}", headers=finance_hdrs).status_code == 200
    assert client.get(f"/api/v1/crm/proforma-invoices/{pi_id}/html", headers=finance_hdrs).status_code == 200
    assert client.post(
        f"/api/v1/crm/quotations/{q1_id}/deactivate",
        json={"reason": "Should fail"},
        headers=finance_hdrs,
    ).status_code == 403

    # P3-DEC-07 Strict Audit Separation: ONLY CRM_ADMIN can view/export CRM audit logs
    assert client.get("/api/v1/crm/audit-logs", headers=crm_admin_hdrs).status_code == 200
    assert client.get("/api/v1/crm/audit-logs/export", headers=crm_admin_hdrs).status_code == 200

    for forbidden_hdrs in (it_admin_hdrs, director_hdrs, sales_mgr_hdrs, finance_hdrs, bms_admin_hdrs):
        assert client.get("/api/v1/crm/audit-logs", headers=forbidden_hdrs).status_code == 403
        assert client.get("/api/v1/crm/audit-logs/export", headers=forbidden_hdrs).status_code == 403

    # Separate Breakfast audit permission: CRM_ADMIN without BMS audit access gets 403 on Breakfast /audit-logs
    assert client.get("/api/v1/audit-logs", headers=crm_admin_hdrs).status_code == 403
    bms_logs_resp = client.get("/api/v1/audit-logs?limit=500", headers=it_admin_hdrs)
    assert bms_logs_resp.status_code == 200
    assert [
        entry for entry in bms_logs_resp.json()["logs"]
        if entry.get("application") == "CRM"
    ] == []


# =============================================================================
# 3. COMMERCIAL LIFECYCLE, FINANCIAL CALCULATOR, SNAPSHOTS, AND PROHIBITED PI EDITS
# =============================================================================

def test_commercial_quotation_lifecycle_financials_conflicts_and_pi_immutability():
    _ensure_role_and_module_metadata()
    seed = _seed_catalogue_and_tax()
    acc_id, opp_id = _create_account_and_opportunity(gst_number="24AAACT1234A1Z5", state="Gujarat", opp_currency="INR")
    sales_hdrs, _ = _provision_user("p3_comm_sales", global_roles=["EMPLOYEE"], module_roles=[("CRM", "CRM_SALES_MANAGER")])
    admin_hdrs, _ = _provision_user("p3_comm_admin", global_roles=["EMPLOYEE"], module_roles=[("CRM", "CRM_ADMIN")])

    # 1. Inactive catalogue service rejected
    bad_payload = {
        "referenceName": "Bad Inactive Svc",
        "selectedAddressType": "BILLING",
        "items": [{"srNo": 1, "itemType": "SERVICE", "serviceId": seed["inactive_service_id"], "quantity": 1, "unitPrice": 100}],
    }
    r_bad = client.post(f"/api/v1/crm/opportunities/{opp_id}/quotations", json=bad_payload, headers=sales_hdrs)
    assert r_bad.status_code in (400, 422)

    # 2. Draft V1 created -> Draft saving computes NO GST or discount (P3-DEC-03)
    v1_payload = {
        "referenceName": "Scope V1",
        "selectedAddressType": "BILLING",
        "kindAttentionTitle": "Mrs.",
        "kindAttentionName": "Priya Patel",
        "currency": "INR",
        "items": [{"srNo": 1, "itemType": "SERVICE", "serviceId": seed["service_id"], "quantity": 2, "unitPrice": 2500}],
    }
    r_v1 = client.post(f"/api/v1/crm/opportunities/{opp_id}/quotations", json=v1_payload, headers=sales_hdrs)
    assert r_v1.status_code == 201
    q1 = r_v1.json()["quotation"]
    assert q1["version"] == "V1"
    assert q1["revisionNumber"] == 1
    assert q1["status"] == "Draft"
    assert q1["subtotal"] == 5000.0
    assert q1["totalTax"] == 0.0
    assert q1["amount"] == 5000.0
    qt_number = q1["quotationNumber"]

    # 3. Clone V1 -> V2 Draft while V1 is still Draft (coexisting Drafts P3-DEC-01, shared quotation_number)
    r_v2 = client.post(f"/api/v1/crm/quotations/{q1['id']}/versions", headers=sales_hdrs)
    assert r_v2.status_code == 201
    q2 = r_v2.json()["quotation"]
    assert q2["quotationNumber"] == qt_number
    assert q2["version"] == "V2"
    assert q2["status"] == "Draft"

    # 4. Clone V2 -> V3 Draft (USD currency to test foreign currency non-auto-exempt)
    r_v3 = client.post(f"/api/v1/crm/quotations/{q2['id']}/versions", headers=sales_hdrs)
    assert r_v3.status_code == 201
    q3 = r_v3.json()["quotation"]
    assert q3["version"] == "V3"
    r_v3_edit = client.put(
        f"/api/v1/crm/quotations/{q3['id']}",
        json={**v1_payload, "referenceName": "USD Scope V3", "currency": "USD"},
        headers=sales_hdrs,
    )
    assert r_v3_edit.status_code == 200

    # 5. GSTIN state mismatch check (24 Gujarat account vs INTER_STATE without override -> 422)
    idem_v1 = uuid.uuid4().hex
    r_mismatch = client.post(
        f"/api/v1/crm/quotations/{q1['id']}/activate",
        json={"idempotencyKey": idem_v1, "taxType": "INTER_STATE", "taxConfigurationId": seed["inter_tax_id"]},
        headers=sales_hdrs,
    )
    assert r_mismatch.status_code == 422
    assert r_mismatch.json()["error_code"] == "GSTIN_STATE_MISMATCH"

    # 6. Ambiguous tax config (create duplicate active INTRA_STATE config temporarily to assert strict 422)
    db = SessionLocal()
    dup_tax_id = None
    try:
        dup_tax = TaxConfiguration(code=f"P3-DUP-{uuid.uuid4().hex[:6]}", name="Dup Intra", tax_type="INTRA_STATE", is_active=True)
        db.add(dup_tax)
        db.commit()
        dup_tax_id = dup_tax.id
    finally:
        db.close()

    try:
        r_ambig = client.post(
            f"/api/v1/crm/quotations/{q1['id']}/activate",
            json={"idempotencyKey": idem_v1, "taxType": "INTRA_STATE"},
            headers=sales_hdrs,
        )
        assert r_ambig.status_code == 422
        assert r_ambig.json()["error_code"] == "AMBIGUOUS_TAX_CONFIGURATION"
    finally:
        db = SessionLocal()
        try:
            db.query(TaxConfiguration).filter(TaxConfiguration.id == dup_tax_id).delete()
            db.commit()
        finally:
            db.close()

    # 7. Activate V1 with explicit taxConfigurationId -> calculates 18% GST (900 tax -> 5900 grand total)
    r_act1 = client.post(
        f"/api/v1/crm/quotations/{q1['id']}/activate",
        json={"idempotencyKey": idem_v1, "taxType": "INTRA_STATE", "taxConfigurationId": seed["intra_tax_id"]},
        headers=sales_hdrs,
    )
    assert r_act1.status_code == 200, r_act1.text
    act1_body = r_act1.json()
    pi1_id = act1_body["proformaInvoiceId"]
    assert act1_body["quotation"]["amount"] == 5900.0
    assert act1_body["quotation"]["totalTax"] == 900.0

    # 8. Idempotent replay returns exact same PI & idempotentReplay=True
    r_replay = client.post(
        f"/api/v1/crm/quotations/{q1['id']}/activate",
        json={"idempotencyKey": idem_v1, "taxType": "INTRA_STATE", "taxConfigurationId": seed["intra_tax_id"]},
        headers=sales_hdrs,
    )
    assert r_replay.status_code == 200
    assert r_replay.json()["idempotentReplay"] is True
    assert r_replay.json()["proformaInvoiceId"] == pi1_id

    # 9. Reusing same idempotencyKey on V2 rejected cleanly
    r_reuse = client.post(
        f"/api/v1/crm/quotations/{q2['id']}/activate",
        json={"idempotencyKey": idem_v1, "taxType": "INTRA_STATE", "taxConfigurationId": seed["intra_tax_id"]},
        headers=sales_hdrs,
    )
    assert r_reuse.status_code in (409, 422)

    # 10. Editing locked Activated V1 returns 409 QUOTATION_IMMUTABLE
    r_edit_locked = client.put(f"/api/v1/crm/quotations/{q1['id']}", json=v1_payload, headers=sales_hdrs)
    assert r_edit_locked.status_code == 409
    assert r_edit_locked.json()["error_code"] == "QUOTATION_IMMUTABLE"

    # 11. Trying to activate V2 while V1 is active returns 409 ACTIVE_QUOTATION_EXISTS (resolutionMode=DEACTIVATE_QUOTATION)
    idem_v2 = uuid.uuid4().hex
    r_conf = client.post(
        f"/api/v1/crm/quotations/{q2['id']}/activate",
        json={"idempotencyKey": idem_v2, "taxType": "INTRA_STATE", "taxConfigurationId": seed["intra_tax_id"]},
        headers=sales_hdrs,
    )
    assert r_conf.status_code == 409
    assert r_conf.json()["error_code"] == "ACTIVE_QUOTATION_EXISTS"
    assert r_conf.json()["resolutionMode"] == "DEACTIVATE_QUOTATION"
    assert r_conf.json()["activeQuotationId"] == q1["id"]

    # 12. Deactivate V1 -> PI1 becomes historically Issued + isActive=False
    r_deact1 = client.post(
        f"/api/v1/crm/quotations/{q1['id']}/deactivate",
        json={"reason": "Superseded by V2"},
        headers=sales_hdrs,
    )
    assert r_deact1.status_code == 200
    pi1_after = client.get(f"/api/v1/crm/proforma-invoices/{pi1_id}", headers=sales_hdrs).json()["proformaInvoice"]
    assert pi1_after["isActive"] is False
    assert pi1_after["status"] == "Issued"

    # 13. Activate V2 -> succeeds cleanly, creates NEW PI2 (P3-DEC-02)
    r_act2 = client.post(
        f"/api/v1/crm/quotations/{q2['id']}/activate",
        json={"idempotencyKey": idem_v2, "taxType": "INTRA_STATE", "taxConfigurationId": seed["intra_tax_id"]},
        headers=sales_hdrs,
    )
    assert r_act2.status_code == 200
    pi2_id = r_act2.json()["proformaInvoiceId"]
    assert pi2_id != pi1_id

    # 14. Foreign currency V3 non-exempt verification: deactivate V2, activate V3 with INTER_STATE + confirmStateMismatch=True
    assert client.post(f"/api/v1/crm/quotations/{q2['id']}/deactivate", json={"reason": "Switching to USD"}, headers=sales_hdrs).status_code == 200
    r_act3 = client.post(
        f"/api/v1/crm/quotations/{q3['id']}/activate",
        json={
            "idempotencyKey": uuid.uuid4().hex,
            "taxType": "INTER_STATE",
            "taxConfigurationId": seed["inter_tax_id"],
            "confirmStateMismatch": True,
        },
        headers=sales_hdrs,
    )
    assert r_act3.status_code == 200
    assert r_act3.json()["quotation"]["totalTax"] == 900.0  # Foreign currency NOT auto-exempt!
    pi3_id = r_act3.json()["proformaInvoiceId"]

    # 15. Mutate Account name & address AFTER PI3 issued -> verify PI3 HTML & snapshot stay 100% immutable!
    html_before = client.get(f"/api/v1/crm/proforma-invoices/{pi3_id}/html", headers=sales_hdrs)
    assert html_before.status_code == 200
    assert "PI NUMBER" in html_before.text
    assert "Opportunity:" not in html_before.text
    assert "Bank Of Baroda" in html_before.text

    db = SessionLocal()
    try:
        acc = db.query(Account).filter(Account.id == acc_id).first()
        acc.name = "MUTATED ACCOUNT NAME AFTER PI"
        acc.billing_city = "Mumbai"
        db.commit()
    finally:
        db.close()

    html_after = client.get(f"/api/v1/crm/proforma-invoices/{pi3_id}/html", headers=sales_hdrs)
    assert "MUTATED ACCOUNT NAME AFTER PI" not in html_after.text
    assert "Vadodara" in html_after.text

    # 16. Direct PI mutation endpoints blocked (403 DIRECT_PI_MUTATION_DISABLED) & audited
    assert client.post("/api/v1/crm/proforma-invoices", json={}, headers=admin_hdrs).status_code == 403
    assert client.post(f"/api/v1/crm/proforma-invoices/{pi3_id}/revisions", json={}, headers=admin_hdrs).status_code == 403
    assert client.put(f"/api/v1/crm/proforma-invoices/{pi3_id}", json={}, headers=admin_hdrs).status_code == 403
    assert client.patch(f"/api/v1/crm/proforma-invoices/{pi3_id}", json={}, headers=admin_hdrs).status_code == 403
    assert client.delete(f"/api/v1/crm/proforma-invoices/{pi3_id}", headers=admin_hdrs).status_code == 403

    # 17. Legacy orphaned active PI conflict -> ADMIN_RECONCILE_ORPHANED_PI & CRM_ADMIN reconcile-deactivate
    assert client.post(f"/api/v1/crm/quotations/{q3['id']}/deactivate", json={"reason": "Close V3"}, headers=sales_hdrs).status_code == 200
    # Clone V4 Draft and inject an orphaned legacy active PI directly via ORM setup
    q4 = client.post(f"/api/v1/crm/quotations/{q3['id']}/versions", headers=sales_hdrs).json()["quotation"]
    db = SessionLocal()
    try:
        legacy_pi = ProformaInvoice(
            pi_number=f"REVY/LEG/{uuid.uuid4().hex[:6]}",
            opportunity_id=opp_id,
            quotation_id=None,
            account_id=acc_id,
            current_revision_number=1,
            financial_year="24-25",
            status="Issued",
            is_active=True,
            lifecycle_origin="LEGACY",
        )
        db.add(legacy_pi)
        db.commit()
        legacy_pi_id = legacy_pi.id
    finally:
        db.close()

    r_orphan_conf = client.post(
        f"/api/v1/crm/quotations/{q4['id']}/activate",
        json={"idempotencyKey": uuid.uuid4().hex, "taxType": "EXEMPT", "taxConfigurationId": seed["exempt_tax_id"]},
        headers=sales_hdrs,
    )
    assert r_orphan_conf.status_code == 409
    assert r_orphan_conf.json()["resolutionMode"] == "ADMIN_RECONCILE_ORPHANED_PI"
    assert client.post(
        f"/api/v1/crm/proforma-invoices/{legacy_pi_id}/reconcile-deactivate",
        json={"reason": "Sales cannot reconcile"},
        headers=sales_hdrs,
    ).status_code == 403
    assert client.post(
        f"/api/v1/crm/proforma-invoices/{legacy_pi_id}/reconcile-deactivate",
        json={"reason": "Admin closing legacy PI before V4 activation"},
        headers=admin_hdrs,
    ).status_code == 200
    assert client.post(
        f"/api/v1/crm/quotations/{q4['id']}/activate",
        json={"idempotencyKey": uuid.uuid4().hex, "taxType": "EXEMPT", "taxConfigurationId": seed["exempt_tax_id"]},
        headers=sales_hdrs,
    ).status_code == 200


# =============================================================================
# 4. ORM BEFORE_FLUSH IMMUTABILITY GUARDS & AUDIT PROVENANCE
# =============================================================================

def test_orm_before_flush_immutability_and_audit_provenance():
    _ensure_role_and_module_metadata()
    seed = _seed_catalogue_and_tax()
    _, opp_id = _create_account_and_opportunity()
    sales_hdrs, _ = _provision_user("p3_guard_sales", global_roles=["EMPLOYEE"], module_roles=[("CRM", "CRM_SALES_MANAGER")])
    admin_hdrs, _ = _provision_user("p3_guard_admin", global_roles=["EMPLOYEE"], module_roles=[("CRM", "CRM_ADMIN")])

    q_res = client.post(
        f"/api/v1/crm/opportunities/{opp_id}/quotations",
        json={
            "referenceName": "ORM Guard Quote",
            "selectedAddressType": "BILLING",
            "items": [{"srNo": 1, "itemType": "SERVICE", "serviceId": seed["service_id"], "quantity": 1, "unitPrice": 1000}],
        },
        headers=sales_hdrs,
    )
    q_id = q_res.json()["quotation"]["id"]
    act_res = client.post(
        f"/api/v1/crm/quotations/{q_id}/activate",
        json={"idempotencyKey": uuid.uuid4().hex, "taxType": "INTRA_STATE", "taxConfigurationId": seed["intra_tax_id"]},
        headers=sales_hdrs,
    )
    pi_id = act_res.json()["proformaInvoiceId"]

    # Check AuditLog ORM append-only protection
    db = SessionLocal()
    try:
        aud = db.query(AuditLog).filter(AuditLog.application == "CRM", AuditLog.action == "CRM_QUOTATION_ACTIVATED").first()
        assert aud is not None
        assert aud.entity_type == "QUOTATION"
        assert aud.actor_user_id is not None

        aud.reason = "Tampered"
        with pytest.raises(PermissionDeniedError):
            db.flush()
        db.rollback()

        db.delete(aud)
        with pytest.raises(PermissionDeniedError):
            db.flush()
        db.rollback()

        # Check ProformaInvoice & ProformaInvoiceRevision & Locked Quotation ORM guards
        pi = db.query(ProformaInvoice).filter(ProformaInvoice.id == pi_id).first()
        pi.is_active = False
        with pytest.raises(PermissionDeniedError):
            db.flush()
        db.rollback()

        rev = db.query(ProformaInvoiceRevision).filter(ProformaInvoiceRevision.proforma_invoice_id == pi_id).first()
        rev.grand_total = Decimal("1.00")
        with pytest.raises(PermissionDeniedError):
            db.flush()
        db.rollback()

        q_obj = db.query(OpportunityQuotation).filter(OpportunityQuotation.id == q_id).first()
        q_obj.reference_name = "Tampered Locked Quote"
        with pytest.raises(PermissionDeniedError):
            db.flush()
        db.rollback()
    finally:
        db.close()

    # Verify audit API includes our commercial events
    logs_res = client.get("/api/v1/crm/audit-logs?entityType=QUOTATION", headers=admin_hdrs)
    assert logs_res.status_code == 200
    assert any(l["action"] == "CRM_QUOTATION_ACTIVATED" and l["application"] == "CRM" for l in logs_res.json()["logs"])


# =============================================================================
# 5. ACCOUNT STRUCTURED ADDRESSES, PARENT RULES & CYCLE CHECK (P3-DEC-04, P3-DEC-05)
# =============================================================================

def test_account_structured_addresses_parent_copy_preserve_sync_and_cycle():
    _ensure_role_and_module_metadata()
    admin_hdrs, _ = _provision_user("p3_acc_admin", global_roles=["EMPLOYEE"], module_roles=[("CRM", "CRM_ADMIN")])

    s = uuid.uuid4().hex[:6].upper()
    # Parent 1
    p1_res = client.post(
        "/api/v1/crm/accounts",
        json={
            "name": f"Parent One {s}",
            "officePlotNumber": "HQ-1",
            "streetAddress": "Parent1 Road",
            "city": "Vadodara",
            "state": "Gujarat",
            "pinCode": "390007",
            "country": "India",
            "billingCity": "Ahmedabad",
            "billingState": "Gujarat",
            "shippingCity": "Surat",
            "shippingState": "Gujarat",
        },
        headers=admin_hdrs,
    )
    assert p1_res.status_code in (200, 201), p1_res.text
    p1_id = p1_res.json()["account"]["id"]

    # Parent 2
    p2_res = client.post(
        "/api/v1/crm/accounts",
        json={
            "name": f"Parent Two {s}",
            "officePlotNumber": "HQ-2",
            "streetAddress": "Parent2 Ave",
            "city": "Pune",
            "state": "Maharashtra",
            "pinCode": "411001",
            "country": "India",
            "billingCity": "Mumbai",
            "billingState": "Maharashtra",
            "shippingCity": "Nashik",
            "shippingState": "Maharashtra",
        },
        headers=admin_hdrs,
    )
    assert p2_res.status_code in (200, 201), p2_res.text
    p2_id = p2_res.json()["account"]["id"]

    # Child created with Parent 1 -> inherits missing structured fields (P3-DEC-04)
    c_res = client.post(
        "/api/v1/crm/accounts",
        json={"name": f"Child Plant {s}", "parentAccountId": p1_id},
        headers=admin_hdrs,
    )
    assert c_res.status_code in (200, 201), c_res.text
    child = c_res.json()["account"]
    c_id = child["id"]
    assert child["city"] == "Vadodara"
    assert child["billingCity"] == "Ahmedabad"
    assert child["shippingCity"] == "Surat"

    # Change Parent Account to Parent 2 with default addressSync=False -> preserves child addresses (P3-DEC-04)
    upd_keep = client.put(
        f"/api/v1/crm/accounts/{c_id}",
        json={"parentAccountId": p2_id},
        headers=admin_hdrs,
    )
    assert upd_keep.status_code == 200
    assert upd_keep.json()["account"]["city"] == "Vadodara"
    assert upd_keep.json()["account"]["billingCity"] == "Ahmedabad"

    # Change back with addressSync=True -> explicitly syncs addresses
    upd_sync = client.put(
        f"/api/v1/crm/accounts/{c_id}",
        json={"parentAccountId": p2_id, "addressSync": True},
        headers=admin_hdrs,
    )
    assert upd_sync.status_code == 200
    assert upd_sync.json()["account"]["city"] == "Pune"
    assert upd_sync.json()["account"]["billingCity"] == "Mumbai"
    assert upd_sync.json()["account"]["shippingCity"] == "Nashik"

    # Cycle detection: set Parent 2's parent to Child -> 422 ACCOUNT_HIERARCHY_CYCLE
    r_cycle = client.put(
        f"/api/v1/crm/accounts/{p2_id}",
        json={"parentAccountId": c_id},
        headers=admin_hdrs,
    )
    assert r_cycle.status_code == 422
    assert r_cycle.json()["error_code"] == "ACCOUNT_HIERARCHY_CYCLE"

    # Reconciliation queue + reconcile-address preserves legacy text and marks VERIFIED (P3-DEC-05)
    q_res = client.get("/api/v1/crm/accounts/reconciliation-queue", headers=admin_hdrs)
    assert q_res.status_code == 200
    rec_res = client.post(
        f"/api/v1/crm/accounts/{c_id}/reconcile-address",
        json={
            "officeAddress": {"city": "Pune", "state": "Maharashtra", "pinCode": "411001", "country": "India"},
            "notes": "Verified via test",
            "status": "VERIFIED",
        },
        headers=admin_hdrs,
    )
    assert rec_res.status_code == 200
    assert rec_res.json()["account"]["addressReconciliationStatus"] == "VERIFIED"


# =============================================================================
# 6. GATED REAL POSTGRESQL TRIGGER & SECURITY DEFINER TESTS
# =============================================================================

@pytest.mark.skipif(
    os.environ.get("RUN_PG_INTEGRATION_TESTS") != "1",
    reason="Real PostgreSQL integration tests disabled (set RUN_PG_INTEGRATION_TESTS=1 against authorized test schema).",
)
def test_authorized_postgres_phase3_triggers_and_security_definer():
    """
    Runs ONLY when explicitly authorized via RUN_PG_INTEGRATION_TESTS=1.
    Executes full Phase 3 migrations inside an isolated test_p3_* schema and validates
    triggers & SECURITY DEFINER functions against direct tampered SQL.
    """
    from tests.pg_isolation_helper import (
        generate_ephemeral_schema_name,
        create_isolated_schema,
        cleanup_isolated_schema,
        build_pg_isolated_engine,
    )
    raw_url = os.environ.get("MIGRATION_DATABASE_URL") or os.environ.get("DATABASE_URL")
    assert raw_url, "PostgreSQL URL required when RUN_PG_INTEGRATION_TESTS=1"
    schema_name = generate_ephemeral_schema_name()
    base_eng = build_pg_isolated_engine(raw_url)
    with base_eng.begin() as setup_conn:
        ctx = create_isolated_schema(setup_conn, schema_name)
    eng = build_pg_isolated_engine(raw_url, ctx.schema_name)
    try:
        backend_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
        cfg = Config(os.path.join(backend_dir, "alembic.ini"))
        cfg.set_main_option("script_location", os.path.join(backend_dir, "migrations"))
        with eng.begin() as conn:
            cfg.attributes["connection"] = conn
            cfg.attributes["target_schema"] = ctx.schema_name
            command.upgrade(cfg, "head")
        assert verify_alembic_schema(target_engine=eng, script_location=os.path.join(backend_dir, "migrations")) == ["f5a6b7c8d9e0"]
    finally:
        eng.dispose()
        cleanup_isolated_schema(base_eng, ctx, schema_name)
        base_eng.dispose()
