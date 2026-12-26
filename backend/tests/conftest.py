import os
import sys
import pytest
from fastapi.testclient import TestClient

os.environ["TESTING"] = "1"

# Add backend directory to sys.path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from app.core.database import Base, SessionLocal, engine, get_db, init_db
from app.main import app
from seed.seed_development import seed_database

@pytest.fixture(scope="session", autouse=True)
def setup_test_database():
    with engine.connect() as conn:
        try:
            res = conn.exec_driver_sql("PRAGMA table_info(leads)").fetchall()
            needs_lead_recreate = False
            lead_name_col = next((c for c in res if c[1] == 'lead_name'), None)
            if lead_name_col and lead_name_col[3] == 1:
                needs_lead_recreate = True
            if res and not any(c[1] == 'connected_date' for c in res):
                needs_lead_recreate = True
            if res and not any(c[1] == 'company_name' for c in res):
                needs_lead_recreate = True
            contact_id_col = next((c for c in res if c[1] == 'contact_id'), None)
            if contact_id_col and contact_id_col[3] == 1:
                needs_lead_recreate = True
            client_status_col = next((c for c in res if c[1] == 'client_status'), None)
            if client_status_col and client_status_col[3] == 1:
                needs_lead_recreate = True

            table_sql_row = conn.exec_driver_sql("SELECT sql FROM sqlite_master WHERE type='table' AND name='leads'").fetchone()
            if table_sql_row and "'Qualified'" not in (table_sql_row[0] or ""):
                needs_lead_recreate = True

            if needs_lead_recreate:
                conn.exec_driver_sql("DROP TABLE IF EXISTS lead_contact_methods")
                conn.exec_driver_sql("DROP TABLE IF EXISTS lead_additional_contacts")
                conn.exec_driver_sql("DROP TABLE IF EXISTS lead_requirement_types")
                conn.exec_driver_sql("DROP TABLE IF EXISTS crm_testing_charges")
                conn.exec_driver_sql("DROP TABLE IF EXISTS crm_sample_test_requests")
                conn.exec_driver_sql("DROP TABLE IF EXISTS crm_sample_submissions")
                conn.exec_driver_sql("DROP TABLE IF EXISTS crm_product_transactions")
                conn.exec_driver_sql("DROP TABLE IF EXISTS crm_consulting_engagements")
                conn.exec_driver_sql("DROP TABLE IF EXISTS lead_communications")
                conn.exec_driver_sql("DROP TABLE IF EXISTS lead_communication_history")
                conn.exec_driver_sql("DROP TABLE IF EXISTS crm_opportunities")
                conn.exec_driver_sql("DROP TABLE IF EXISTS leads")
                conn.commit()

            chg_cols = conn.exec_driver_sql("PRAGMA table_info(crm_testing_charges)").fetchall()
            if chg_cols and not any(c[1] == 'agreed_unit_rate' for c in chg_cols):
                conn.exec_driver_sql("DROP TABLE IF EXISTS crm_testing_charges")
                conn.commit()

            opp_cols = conn.exec_driver_sql("PRAGMA table_info(crm_opportunities)").fetchall()
            opp_acc_col = next((c for c in opp_cols if c[1] == 'account_id'), None)
            opp_sql_row = conn.exec_driver_sql("SELECT sql FROM sqlite_master WHERE type='table' AND name='crm_opportunities'").fetchone()
            needs_opp_recreate = False
            if opp_cols and (not any(c[1] == 'stage' for c in opp_cols) or (opp_acc_col and opp_acc_col[3] == 1)):
                needs_opp_recreate = True
            if opp_sql_row and "'PI Issued'" not in (opp_sql_row[0] or ""):
                needs_opp_recreate = True

            if needs_opp_recreate:
                conn.exec_driver_sql("DROP TABLE IF EXISTS crm_opportunity_stage_history")
                conn.exec_driver_sql("DROP TABLE IF EXISTS crm_opportunity_quotation_items")
                conn.exec_driver_sql("DROP TABLE IF EXISTS crm_proforma_invoice_items")
                conn.exec_driver_sql("DROP TABLE IF EXISTS crm_proforma_invoice_revisions")
                conn.exec_driver_sql("DROP TABLE IF EXISTS crm_proforma_invoices")
                conn.exec_driver_sql("DROP TABLE IF EXISTS crm_opportunity_quotations")
                conn.exec_driver_sql("DROP TABLE IF EXISTS crm_milestones")
                conn.exec_driver_sql("DROP TABLE IF EXISTS crm_product_transactions")
                conn.exec_driver_sql("DROP TABLE IF EXISTS crm_sample_submissions")
                conn.exec_driver_sql("DROP TABLE IF EXISTS crm_consulting_engagements")
                conn.exec_driver_sql("DROP TABLE IF EXISTS crm_opportunities")
                conn.commit()

            if opp_cols and not any(c[1] == 'sub_status' for c in opp_cols):
                conn.exec_driver_sql("ALTER TABLE crm_opportunities ADD COLUMN sub_status VARCHAR(255)")
                conn.commit()
            if opp_cols and not any(c[1] == 'currency_id' for c in opp_cols):
                conn.exec_driver_sql("ALTER TABLE crm_opportunities ADD COLUMN currency_id VARCHAR(36)")
                conn.commit()
            if opp_cols and not any(c[1] == 'client_status' for c in opp_cols):
                conn.exec_driver_sql("ALTER TABLE crm_opportunities ADD COLUMN client_status VARCHAR(50)")
                conn.commit()

            curr_cols = conn.exec_driver_sql("PRAGMA table_info(crm_currencies)").fetchall()
            if curr_cols and not any(c[1] == 'exchange_rate' for c in curr_cols):
                conn.exec_driver_sql("ALTER TABLE crm_currencies ADD COLUMN exchange_rate NUMERIC(18, 6) NOT NULL DEFAULT 1.0")
                conn.commit()

            lead_cols = conn.exec_driver_sql("PRAGMA table_info(leads)").fetchall()
            if lead_cols and not any(c[1] == 'legacy_lifecycle_status' for c in lead_cols):
                conn.exec_driver_sql("ALTER TABLE leads ADD COLUMN legacy_lifecycle_status VARCHAR(50)")
                conn.commit()
            if lead_cols and not any(c[1] == 'currency_id' for c in lead_cols):
                conn.exec_driver_sql("ALTER TABLE leads ADD COLUMN currency_id VARCHAR(36)")
                conn.commit()
            for new_col, col_def in (
                ('contact_person_name', 'VARCHAR(200)'),
                ('alternate_mobile', 'VARCHAR(50)'),
                ('city', 'VARCHAR(100)'),
                ('state', 'VARCHAR(100)'),
                ('country', 'VARCHAR(100)'),
                ('postal_code', 'VARCHAR(30)'),
            ):
                if lead_cols and not any(c[1] == new_col for c in lead_cols):
                    conn.exec_driver_sql(f"ALTER TABLE leads ADD COLUMN {new_col} {col_def}")
                    conn.commit()

            comm_cols = conn.exec_driver_sql("PRAGMA table_info(lead_communications)").fetchall()
            if comm_cols and not any(c[1] == 'opportunity_id' for c in comm_cols):
                conn.exec_driver_sql("ALTER TABLE lead_communications ADD COLUMN opportunity_id VARCHAR(36)")
            if comm_cols and not any(c[1] == 'subject' for c in comm_cols):
                conn.exec_driver_sql("ALTER TABLE lead_communications ADD COLUMN subject VARCHAR(255)")
            if comm_cols and not any(c[1] == 'interaction_source' for c in comm_cols):
                conn.exec_driver_sql("ALTER TABLE lead_communications ADD COLUMN interaction_source VARCHAR(50) DEFAULT 'Manual'")
            if comm_cols and not any(c[1] == 'nurturing_activity_id' for c in comm_cols):
                conn.exec_driver_sql("ALTER TABLE lead_communications ADD COLUMN nurturing_activity_id VARCHAR(36)")
            if comm_cols and not any(c[1] == 'updated_at' for c in comm_cols):
                conn.exec_driver_sql("ALTER TABLE lead_communications ADD COLUMN updated_at TIMESTAMP")
            conn.commit()

            acc_cols = conn.exec_driver_sql("PRAGMA table_info(accounts)").fetchall()
            existing_acc = [c[1] for c in acc_cols]
            for col, col_type in [
                ("site_name", "VARCHAR(255)"),
                ("business_area", "VARCHAR(50)"),
                ("country", "VARCHAR(100)"),
                ("state", "VARCHAR(100)"),
                ("city", "VARCHAR(100)"),
                ("billing_address", "TEXT"),
                ("shipping_address", "TEXT"),
                ("gst_number", "VARCHAR(30)"),
                ("pan_number", "VARCHAR(20)"),
                ("parent_account_id", "VARCHAR(36)"),
                ("customer_id", "VARCHAR(100)"),
                ("created_by_id", "VARCHAR(36)"),
                ("updated_by_id", "VARCHAR(36)"),
                ("office_plot_number", "VARCHAR(100)"),
                ("street_address", "VARCHAR(255)"),
                ("pin_code", "VARCHAR(20)"),
                ("billing_office_plot_number", "VARCHAR(100)"),
                ("billing_street_address", "VARCHAR(255)"),
                ("billing_city", "VARCHAR(100)"),
                ("billing_state", "VARCHAR(100)"),
                ("billing_pin_code", "VARCHAR(20)"),
                ("billing_country", "VARCHAR(100)"),
                ("shipping_office_plot_number", "VARCHAR(100)"),
                ("shipping_street_address", "VARCHAR(255)"),
                ("shipping_city", "VARCHAR(100)"),
                ("shipping_state", "VARCHAR(100)"),
                ("shipping_pin_code", "VARCHAR(20)"),
                ("shipping_country", "VARCHAR(100)"),
                ("address_reconciliation_status", "VARCHAR(30) DEFAULT 'NOT_REVIEWED'"),
                ("address_reconciliation_notes", "TEXT"),
                ("address_reconciled_at", "DATETIME"),
                ("address_reconciled_by_id", "VARCHAR(36)"),
            ]:
                if acc_cols and col not in existing_acc:
                    conn.exec_driver_sql(f"ALTER TABLE accounts ADD COLUMN {col} {col_type}")
            conn.commit()

            audit_cols = conn.exec_driver_sql("PRAGMA table_info(audit_logs)").fetchall()
            existing_audit = [c[1] for c in audit_cols]
            for col, col_type in [
                ("actor_user_id", "VARCHAR(36)"),
                ("entity_type", "VARCHAR(60)"),
                ("version_reference", "VARCHAR(100)"),
                ("reason", "TEXT"),
            ]:
                if audit_cols and col not in existing_audit:
                    conn.exec_driver_sql(f"ALTER TABLE audit_logs ADD COLUMN {col} {col_type}")
            conn.commit()

            quote_cols = conn.exec_driver_sql("PRAGMA table_info(crm_opportunity_quotations)").fetchall()
            existing_quotes = [c[1] for c in quote_cols]
            for col, col_type in [
                ("subtotal", "NUMERIC(14, 2) DEFAULT 0.0"),
                ("tax_type", "VARCHAR(50) DEFAULT 'INTRA_STATE'"),
                ("tax_configuration_id", "VARCHAR(36)"),
                ("cgst_amount", "NUMERIC(14, 2) DEFAULT 0.0"),
                ("sgst_amount", "NUMERIC(14, 2) DEFAULT 0.0"),
                ("igst_amount", "NUMERIC(14, 2) DEFAULT 0.0"),
                ("total_tax", "NUMERIC(14, 2) DEFAULT 0.0"),
                ("discount_amount", "NUMERIC(14, 2) DEFAULT 0.0"),
                ("reference_name", "VARCHAR(255)"),
                ("parent_version_id", "VARCHAR(36)"),
                ("selected_address_type", "VARCHAR(20) DEFAULT 'BILLING'"),
                ("address_snapshot", "JSON"),
                ("kind_attention_title", "VARCHAR(10)"),
                ("kind_attention_name", "VARCHAR(255)"),
                ("activated_at", "DATETIME"),
                ("activated_by_id", "VARCHAR(36)"),
                ("deactivated_at", "DATETIME"),
                ("deactivated_by_id", "VARCHAR(36)"),
                ("deactivation_reason", "TEXT"),
                ("activation_idempotency_key", "VARCHAR(100)"),
            ]:
                if quote_cols and col not in existing_quotes:
                    conn.exec_driver_sql(f"ALTER TABLE crm_opportunity_quotations ADD COLUMN {col} {col_type}")
            conn.commit()

            q_item_cols = conn.exec_driver_sql("PRAGMA table_info(crm_opportunity_quotation_items)").fetchall()
            existing_q_items = [c[1] for c in q_item_cols]
            for col, col_type in [
                ("discount_amount", "NUMERIC(18, 4) DEFAULT 0.0"),
                ("sr_no", "INTEGER DEFAULT 1"),
                ("notes", "TEXT"),
            ]:
                if q_item_cols and col not in existing_q_items:
                    conn.exec_driver_sql(f"ALTER TABLE crm_opportunity_quotation_items ADD COLUMN {col} {col_type}")
            conn.commit()

            pi_cols = conn.exec_driver_sql("PRAGMA table_info(crm_proforma_invoices)").fetchall()
            pi_q_col = next((c for c in pi_cols if c[1] == "quotation_id"), None)
            if pi_q_col and pi_q_col[3] == 1:
                conn.exec_driver_sql("DROP TABLE IF EXISTS crm_proforma_invoice_items")
                conn.exec_driver_sql("DROP TABLE IF EXISTS crm_proforma_invoice_revisions")
                conn.exec_driver_sql("DROP TABLE IF EXISTS crm_proforma_invoices")
                conn.commit()
                pi_cols = []
            existing_pi = [c[1] for c in pi_cols]
            for col, col_type in [
                ("is_active", "BOOLEAN DEFAULT 0"),
                ("lifecycle_origin", "VARCHAR(30) DEFAULT 'ACTIVATION'"),
                ("issued_at", "DATETIME"),
                ("deactivated_at", "DATETIME"),
                ("deactivated_by_id", "VARCHAR(36)"),
                ("subtotal_amount", "NUMERIC(14, 2) DEFAULT 0.0"),
                ("discount_amount", "NUMERIC(14, 2) DEFAULT 0.0"),
                ("taxable_amount", "NUMERIC(14, 2) DEFAULT 0.0"),
            ]:
                if pi_cols and col not in existing_pi:
                    conn.exec_driver_sql(f"ALTER TABLE crm_proforma_invoices ADD COLUMN {col} {col_type}")
            conn.commit()

            pi_rev_cols = conn.exec_driver_sql("PRAGMA table_info(crm_proforma_invoice_revisions)").fetchall()
            existing_pi_rev = [c[1] for c in pi_rev_cols]
            for col, col_type in [
                ("reference_name", "VARCHAR(255)"),
                ("kind_attention_title", "VARCHAR(10)"),
                ("kind_attention_name", "VARCHAR(255)"),
                ("address_snapshot", "JSON"),
                ("discount_amount", "NUMERIC(18, 4) DEFAULT 0.0"),
                ("financial_snapshot", "JSON"),
            ]:
                if pi_rev_cols and col not in existing_pi_rev:
                    conn.exec_driver_sql(f"ALTER TABLE crm_proforma_invoice_revisions ADD COLUMN {col} {col_type}")
            conn.commit()

            pi_item_cols = conn.exec_driver_sql("PRAGMA table_info(crm_proforma_invoice_items)").fetchall()
            existing_pi_items = [c[1] for c in pi_item_cols]
            for col, col_type in [
                ("unit_price", "NUMERIC(14, 2) DEFAULT 0.0"),
                ("discount_amount", "NUMERIC(14, 2) DEFAULT 0.0"),
            ]:
                if pi_item_cols and col not in existing_pi_items:
                    conn.exec_driver_sql(f"ALTER TABLE crm_proforma_invoice_items ADD COLUMN {col} {col_type}")
            conn.commit()

            con_cols = conn.exec_driver_sql("PRAGMA table_info(contacts)").fetchall()
            existing_con = [c[1] for c in con_cols]
            for col, col_type in [
                ("first_name", "VARCHAR(100)"),
                ("last_name", "VARCHAR(100)"),
                ("whatsapp_number", "VARCHAR(30)"),
                ("is_primary", "BOOLEAN DEFAULT 0"),
                ("created_by_id", "VARCHAR(36)"),
                ("updated_by_id", "VARCHAR(36)"),
            ]:
                if con_cols and col not in existing_con:
                    conn.exec_driver_sql(f"ALTER TABLE contacts ADD COLUMN {col} {col_type}")
            conn.commit()

            if lead_cols:
                existing_lead = [c[1] for c in lead_cols]
                for col, col_type in [
                    ("disqualification_reason", "TEXT"),
                    ("converted_at", "DATETIME"),
                    ("converted_by_id", "VARCHAR(36)"),
                ]:
                    if col not in existing_lead:
                        conn.exec_driver_sql(f"ALTER TABLE leads ADD COLUMN {col} {col_type}")
                conn.commit()

            if opp_cols:
                existing_opp = [c[1] for c in opp_cols]
                for col, col_type in [
                    ("won_reason", "TEXT"),
                    ("closed_by_id", "VARCHAR(36)"),
                    ("reopened_at", "DATETIME"),
                    ("reopened_by_id", "VARCHAR(36)"),
                ]:
                    if col not in existing_opp:
                        conn.exec_driver_sql(f"ALTER TABLE crm_opportunities ADD COLUMN {col} {col_type}")
                conn.commit()

            srv_cols = conn.exec_driver_sql("PRAGMA table_info(crm_services)").fetchall()
            if srv_cols and any(c[1] == 'subcategory_id' for c in srv_cols):
                conn.exec_driver_sql("DROP TABLE IF EXISTS crm_quotation_items")
                conn.exec_driver_sql("DROP TABLE IF EXISTS crm_package_components")
                conn.exec_driver_sql("DROP TABLE IF EXISTS crm_package_versions")
                conn.exec_driver_sql("DROP TABLE IF EXISTS crm_packages")
                conn.exec_driver_sql("DROP TABLE IF EXISTS crm_service_price_history")
                conn.exec_driver_sql("DROP TABLE IF EXISTS crm_services")
                conn.exec_driver_sql("DROP TABLE IF EXISTS crm_service_subcategories")
                conn.commit()

            bev_cols = conn.exec_driver_sql("PRAGMA table_info(bms_beverages)").fetchall()
            if bev_cols and not any(c[1] == 'description' for c in bev_cols):
                conn.exec_driver_sql("DROP TABLE IF EXISTS bms_beverage_entries")
                conn.exec_driver_sql("DROP TABLE IF EXISTS bms_beverages")
                conn.commit()

            bev_ent_cols = conn.exec_driver_sql("PRAGMA table_info(bms_beverage_entries)").fetchall()
            if bev_ent_cols and not any(c[1] == 'source' for c in bev_ent_cols):
                conn.exec_driver_sql("DROP TABLE IF EXISTS bms_beverage_entries")
                conn.commit()

            mis_cols = conn.exec_driver_sql("PRAGMA table_info(mis_records)").fetchall()
            if mis_cols and not any(c[1] == 'status_remarks_submitted_at' for c in mis_cols):
                conn.exec_driver_sql("ALTER TABLE mis_records ADD COLUMN status_remarks_submitted_at DATETIME")
                conn.commit()

            user_cols = conn.exec_driver_sql("PRAGMA table_info(users)").fetchall()
            if user_cols:
                if not any(c[1] == 'department' for c in user_cols):
                    conn.exec_driver_sql("ALTER TABLE users ADD COLUMN department VARCHAR(100)")
                if not any(c[1] == 'user_role' for c in user_cols):
                    conn.exec_driver_sql("ALTER TABLE users ADD COLUMN user_role VARCHAR(50)")
                conn.commit()
        except Exception:
            pass
    init_db()
    if os.getenv("RUN_SEED") == "1":
        seed_database()
        from app.core.init_roles import ensure_roles_and_permissions
        from app.core.init_modules import ensure_modules_and_memberships
        ensure_roles_and_permissions()
        ensure_modules_and_memberships()
    yield

@pytest.fixture
def client():
    with TestClient(app) as c:
        yield c

@pytest.fixture
def auth_headers(client):
    # Log in as IT Admin
    res = client.post("/api/v1/auth/login", json={"username": "vasudev", "password": "Vasudev123"})
    assert res.status_code == 200, f"Login failed: {res.text}"
    token = res.json()["token"]
    return {
        "Authorization": f"Bearer {token}",
        "X-Role-Used": "IT_ADMIN"
    }

@pytest.fixture
def employee_headers(client):
    # Log in as normal employee Jyoti
    res = client.post("/api/v1/auth/login", json={"username": "jyoti", "password": "Jyoti123"})
    assert res.status_code == 200, f"Login failed: {res.text}"
    token = res.json()["token"]
    return {
        "Authorization": f"Bearer {token}",
        "X-Role-Used": "EMPLOYEE"
    }

@pytest.fixture
def finance_headers(client):
    # Log in as Finance Manager
    res = client.post("/api/v1/auth/login", json={"username": "finance.manager", "password": "Finance123"})
    assert res.status_code == 200, f"Login failed: {res.text}"
    token = res.json()["token"]
    return {
        "Authorization": f"Bearer {token}",
        "X-Role-Used": "FINANCE_MANAGER"
    }

@pytest.fixture
def breakfast_admin_headers(client):
    # Log in as Breakfast Admin Faiz
    res = client.post("/api/v1/auth/login", json={"username": "faiz", "password": "Faiz123"})
    assert res.status_code == 200, f"Login failed: {res.text}"
    token = res.json()["token"]
    return {
        "Authorization": f"Bearer {token}",
        "X-Role-Used": "BREAKFAST_ADMIN"
    }

@pytest.fixture
def ceo_headers(client):
    res = client.post("/api/v1/auth/login", json={"username": "rajneesh", "password": "Rajneesh123"})
    assert res.status_code == 200, f"Login failed: {res.text}"
    token = res.json()["token"]
    return {
        "Authorization": f"Bearer {token}",
        "X-Role-Used": "CEO"
    }




