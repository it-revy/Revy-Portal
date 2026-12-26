import pytest
from decimal import Decimal
from datetime import date, datetime
from app.core.database import SessionLocal
import app.models
from app.crm.model import Opportunity, OpportunityQuotation, Account, Contact
from app.crm.catalogue_model import ServiceCategory, Service, TaxConfiguration, TaxRate, BillingUnit
from app.crm.invoice_model import CrmCompanySettings, ProformaInvoice, ProformaInvoiceRevision, ProformaInvoiceItem
from app.crm.invoice_service import ProformaInvoiceService, format_inr, get_financial_year


@pytest.fixture
def db_session():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


@pytest.fixture
def sample_crm_data(db_session):
    # Ensure Account
    account = db_session.query(Account).filter(Account.name == "ALCHEMY CLEANTECH TEST").first()
    if not account:
        account = Account(
            account_id="ACC-TEST-001",
            customer_id="TS-ACPL-OCT26",
            name="ALCHEMY CLEANTECH TEST",
            address="Plot 54A, Flat 102\nGyandeep CHS, Sector 14\nNavi Mumbai",
            billing_address="Plot 54A, Flat 102\nGyandeep CHS, Sector 14\nNavi Mumbai",
            billing_office_plot_number="Plot 54A, Flat 102",
            billing_street_address="Gyandeep CHS, Sector 14",
            billing_city="Navi Mumbai",
            billing_state="Maharashtra",
            billing_pin_code="400705",
            billing_country="India",
            gst_number="27ABBCA6948A1ZU",
            pan_number="ABBCA6948A",
            phone="+91-9876543210",
            email="contact@alchemycleantech.com"
        )
        db_session.add(account)
        db_session.commit()
        db_session.refresh(account)
    else:
        account.billing_city = account.billing_city or "Navi Mumbai"
        account.billing_state = account.billing_state or "Maharashtra"
        account.billing_country = account.billing_country or "India"
        db_session.commit()

    # Ensure Contact
    contact = db_session.query(Contact).filter(Contact.account_id == account.id).first()
    if not contact:
        contact = Contact(
            contact_id="CON-TEST-001",
            account_id=account.id,
            name="Sharvil Shah",
            first_name="Sharvil",
            last_name="Shah",
            email="sharvil@alchemycleantech.com",
            mobile_number="+91-9876543210",
            is_primary=True
        )
        db_session.add(contact)
        db_session.commit()

    # Always create an isolated Opportunity per fixture call so Phase 3 immutability guards are respected
    import uuid as _uuid
    opp_uid = _uuid.uuid4().hex[:8].upper()
    opp = Opportunity(
        opportunity_id=f"OPP-PI-{opp_uid}",
        account_id=account.id,
        name=f"Waste Water Characterization Test Opp {opp_uid}",
        stage="Offer",
        estimated_value=50000.0,
        currency="INR"
    )
    db_session.add(opp)
    db_session.commit()
    db_session.refresh(opp)

    # Ensure Category & Services
    cat = db_session.query(ServiceCategory).filter(ServiceCategory.code == "LAB-01").first()
    if not cat:
        cat = ServiceCategory(code="LAB-01", name="PHYSICAL CHARACTERISTICS", is_active=True)
        db_session.add(cat)
        db_session.commit()
        db_session.refresh(cat)

    unit = db_session.query(BillingUnit).filter(BillingUnit.code == "TEST").first()
    if not unit:
        unit = BillingUnit(code="TEST", name="Per Test", is_active=True)
        db_session.add(unit)
        db_session.commit()
        db_session.refresh(unit)

    svc_ph = db_session.query(Service).filter(Service.name == "pH").first()
    if not svc_ph:
        svc_ph = Service(
            service_code="LAB-02-002",
            name="pH",
            category_id=cat.id,
            billing_unit_id=unit.id,
            standard_price=Decimal("100.00"),
            is_active=True
        )
        db_session.add(svc_ph)

    svc_cod = db_session.query(Service).filter(Service.name == "COD mg/l").first()
    if not svc_cod:
        svc_cod = Service(
            service_code="LAB-02-005",
            name="COD mg/l",
            category_id=cat.id,
            billing_unit_id=unit.id,
            standard_price=Decimal("1000.00"),
            is_active=True
        )
        db_session.add(svc_cod)

    # Tax Config
    tax = db_session.query(TaxConfiguration).filter(TaxConfiguration.name == "GST 18%").first()
    if not tax:
        tax = TaxConfiguration(code="TAX-GST-18", name="GST 18%", tax_type="INTRA_STATE", is_active=True)
        db_session.add(tax)
        db_session.flush()
        r1 = TaxRate(configuration_id=tax.id, component_name="CGST", rate_percentage=Decimal("9.0"), is_active=True)
        r2 = TaxRate(configuration_id=tax.id, component_name="SGST", rate_percentage=Decimal("9.0"), is_active=True)
        db_session.add_all([r1, r2])

    db_session.commit()
    return {"account": account, "opportunity": opp, "services": [svc_ph, svc_cod], "tax": tax}


def test_company_settings_api(client, auth_headers):
    """Verify Company & Invoice Configuration GET and Admin PUT."""
    # 1. GET Settings
    res = client.get("/api/v1/crm/company-settings", headers=auth_headers)
    assert res.status_code == 200, res.text
    data = res.json()
    assert "REVY Environmental Solutions" in data["companyName"]
    assert data["bankName"] == "Bank Of Baroda, Alkapuri Branch"
    assert data["bankAccountNumber"] == "01880200001183"
    assert data["bankIfsc"] == "BARB0ALKAPU"

    # 2. PUT Settings (update signatory / terms)
    update_res = client.put("/api/v1/crm/company-settings", headers=auth_headers, json={
        "signatoryTitle": "Managing Director",
        "serviceDescription": "Advanced Waste Water & Bio-methanation Testing"
    })
    assert update_res.status_code == 200, update_res.text
    up_data = update_res.json()
    assert up_data["signatoryTitle"] == "Managing Director"
    assert up_data["serviceDescription"] == "Advanced Waste Water & Bio-methanation Testing"


def test_financial_year_pi_numbering(db_session):
    """Verify sequential PI numbering in REVY/PI/YYYY-YY/XXXX format."""
    inv_service = ProformaInvoiceService(db_session)

    # Test FY calculation
    assert get_financial_year(date(2026, 10, 29)) == "2026-27"
    assert get_financial_year(date(2027, 2, 15)) == "2026-27"
    assert get_financial_year(date(2027, 4, 1)) == "2027-28"

    # Test sequential generation
    num1, fy1 = inv_service.get_next_pi_number(date(2026, 10, 29), commit=True)
    assert num1.startswith("REVY/PI/2026-27/")
    num2, fy2 = inv_service.get_next_pi_number(date(2026, 11, 1), commit=True)
    assert num2.startswith("REVY/PI/2026-27/")

    seq1 = int(num1.split("/")[-1])
    seq2 = int(num2.split("/")[-1])
    assert seq2 == seq1 + 1


def test_quotation_save_single_current(client, auth_headers, sample_crm_data):
    """Verify legacy save-current route is retired and Phase 3 Draft/Versioning works pre-tax (P3-DEC-01, P3-DEC-03)."""
    opp = sample_crm_data["opportunity"]
    svc1 = sample_crm_data["services"][0]
    svc2 = sample_crm_data["services"][1]

    # Legacy route must return 403 ROUTE_RETIRED
    legacy_res = client.post(
        f"/api/v1/crm/opportunities/{opp.id}/quotations/save-current",
        headers=auth_headers,
        json={"title": "Legacy Quotation", "items": []},
    )
    assert legacy_res.status_code == 403
    assert legacy_res.json().get("error_code") == "ROUTE_RETIRED"

    # Phase 3 Draft creation: pre-tax totals only, zero GST in Draft
    draft_payload = {
        "referenceName": "Initial Quotation for Opp",
        "selectedAddressType": "BILLING",
        "currency": "INR",
        "items": [
            {"srNo": 1, "itemType": "SERVICE", "serviceId": svc1.id, "quantity": 8, "unitPrice": 100.0},
            {"srNo": 2, "itemType": "SERVICE", "serviceId": svc2.id, "quantity": 4, "unitPrice": 1000.0},
        ],
    }
    res = client.post(f"/api/v1/crm/opportunities/{opp.id}/quotations", headers=auth_headers, json=draft_payload)
    assert res.status_code == 201, res.text
    q_data = res.json()["quotation"]
    assert q_data["quotationNumber"].startswith("QT-")
    assert q_data["version"] == "V1"
    assert len(q_data["items"]) == 2
    assert q_data["subtotal"] == 4800.0
    assert q_data["totalTax"] == 0.0
    assert q_data["amount"] == 4800.0

    # Clone V2 Draft sharing the same QT-xxxxx number
    res2 = client.post(f"/api/v1/crm/quotations/{q_data['id']}/versions", headers=auth_headers)
    assert res2.status_code == 201, res2.text
    q2_data = res2.json()["quotation"]
    assert q2_data["quotationNumber"] == q_data["quotationNumber"]
    assert q2_data["version"] == "V2"
    assert q2_data["status"] == "Draft"


def test_proforma_invoice_preview_no_sequence_consumed(client, auth_headers, sample_crm_data):
    """Verify preview calculates totals and renders HTML without consuming sequential PI number."""
    opp = sample_crm_data["opportunity"]
    svc1 = sample_crm_data["services"][0]

    before_col = client.get("/api/v1/crm/collateral?view=invoices", headers=auth_headers)
    assert before_col.status_code == 200
    before_count = before_col.json()["totalCount"]

    # Create a Draft quotation first
    q_create = client.post(
        f"/api/v1/crm/opportunities/{opp.id}/quotations",
        headers=auth_headers,
        json={
            "referenceName": "Preview Draft",
            "selectedAddressType": "BILLING",
            "items": [{"srNo": 1, "itemType": "SERVICE", "serviceId": svc1.id, "quantity": 8, "unitPrice": 100.0}],
        },
    )
    assert q_create.status_code == 201, q_create.text
    q = q_create.json()["quotation"]

    preview_payload = {
        "opportunity_id": opp.id,
        "quotation_id": q["id"],
        "tax_type": "INTRA_STATE",
        "items": [
            {"name": "Analysis of pH", "quantity": 8, "rate": 100.0, "unit": "Test"},
            {"name": "COD mg/l", "quantity": 2, "rate": 1000.0, "unit": "Test"},
        ],
    }

    res = client.post("/api/v1/crm/proforma-invoices/preview", headers=auth_headers, json=preview_payload)
    assert res.status_code == 200, res.text
    data = res.json()
    assert data["previewNumber"] == "DRAFT-PREVIEW"
    assert data["totals"]["subtotal"] == 2800.0
    assert "PROFORMA INVOICE" in data["html"]
    assert "DRAFT-PREVIEW" in data["html"]

    # Verify no new PI was persisted to database
    col_res = client.get("/api/v1/crm/collateral?view=invoices", headers=auth_headers)
    assert col_res.status_code == 200
    assert col_res.json()["totalCount"] == before_count


def test_approve_quotation_and_create_invoice_flow(client, auth_headers, sample_crm_data):
    """Approved Phase 3 lifecycle: direct PI endpoints blocked (403); Quotation Activation issues immutable sequential PIs (P3-DEC-02, P3-DEC-06)."""
    import uuid as _uuid
    opp = sample_crm_data["opportunity"]
    svc1, svc2 = sample_crm_data["services"][0], sample_crm_data["services"][1]
    tax = sample_crm_data["tax"]

    # 1. Create Draft V1
    q_res = client.post(
        f"/api/v1/crm/opportunities/{opp.id}/quotations",
        headers=auth_headers,
        json={
            "referenceName": "Lifecycle Flow V1",
            "selectedAddressType": "BILLING",
            "items": [
                {"srNo": 1, "itemType": "SERVICE", "serviceId": svc1.id, "quantity": 8, "unitPrice": 100.0},
                {"srNo": 2, "itemType": "SERVICE", "serviceId": svc2.id, "quantity": 4, "unitPrice": 1000.0},
            ],
        },
    )
    assert q_res.status_code == 201, q_res.text
    q1 = q_res.json()["quotation"]

    # 2. Direct POST /proforma-invoices MUST fail 403 DIRECT_PI_MUTATION_DISABLED
    direct_res = client.post(
        "/api/v1/crm/proforma-invoices",
        headers=auth_headers,
        json={"opportunity_id": opp.id, "quotation_id": q1["id"], "tax_type": "INTRA_STATE", "items": []},
    )
    assert direct_res.status_code == 403
    assert direct_res.json().get("error_code") == "DIRECT_PI_MUTATION_DISABLED"

    # 3. Activate V1 -> generates sequential PI1 (confirmStateMismatch=True since account is MH vs REVY GJ)
    act1_res = client.post(
        f"/api/v1/crm/quotations/{q1['id']}/activate",
        headers=auth_headers,
        json={"idempotencyKey": _uuid.uuid4().hex, "taxType": "INTRA_STATE", "taxConfigurationId": tax.id, "confirmStateMismatch": True},
    )
    assert act1_res.status_code == 200, act1_res.text
    pi_id = act1_res.json()["proformaInvoiceId"]
    pi_number = act1_res.json()["piNumber"]
    assert pi_number.startswith("REVY/PI/")

    detail_res = client.get(f"/api/v1/crm/proforma-invoices/{pi_id}", headers=auth_headers)
    assert detail_res.status_code == 200, detail_res.text
    pi = detail_res.json()["proformaInvoice"]
    assert pi["isActive"] is True
    rev1 = pi["currentRevision"]
    assert rev1["subtotal"] == 4800.0
    assert rev1["grandTotal"] == 5664.0

    # 4. Standalone PI revision creation MUST fail 403 DIRECT_PI_MUTATION_DISABLED
    rev_res = client.post(f"/api/v1/crm/proforma-invoices/{pi_id}/revisions", headers=auth_headers, json={})
    assert rev_res.status_code == 403
    assert rev_res.json().get("error_code") == "DIRECT_PI_MUTATION_DISABLED"

    # 5. Approved revision workflow: Clone V2, deactivate V1, update V2 and activate -> new PI2, PI1 preserved inactive
    v2_res = client.post(f"/api/v1/crm/quotations/{q1['id']}/versions", headers=auth_headers)
    assert v2_res.status_code == 201
    q2 = v2_res.json()["quotation"]

    assert client.post(f"/api/v1/crm/quotations/{q1['id']}/deactivate", headers=auth_headers, json={"reason": "Customer revised qty"}).status_code == 200
    assert client.put(
        f"/api/v1/crm/quotations/{q2['id']}",
        headers=auth_headers,
        json={
            "referenceName": "Lifecycle Flow V2",
            "selectedAddressType": "BILLING",
            "items": [
                {"srNo": 1, "itemType": "SERVICE", "serviceId": svc1.id, "quantity": 10, "unitPrice": 100.0},
                {"srNo": 2, "itemType": "SERVICE", "serviceId": svc2.id, "quantity": 4, "unitPrice": 1000.0},
            ],
        },
    ).status_code == 200

    act2_res = client.post(
        f"/api/v1/crm/quotations/{q2['id']}/activate",
        headers=auth_headers,
        json={"idempotencyKey": _uuid.uuid4().hex, "taxType": "INTRA_STATE", "taxConfigurationId": tax.id, "confirmStateMismatch": True},
    )
    assert act2_res.status_code == 200, act2_res.text
    pi2_id = act2_res.json()["proformaInvoiceId"]
    assert pi2_id != pi_id

    pi1_after = client.get(f"/api/v1/crm/proforma-invoices/{pi_id}", headers=auth_headers).json()["proformaInvoice"]
    pi2_after = client.get(f"/api/v1/crm/proforma-invoices/{pi2_id}", headers=auth_headers).json()["proformaInvoice"]
    assert pi1_after["isActive"] is False
    assert pi1_after["status"] == "Issued"
    assert pi2_after["isActive"] is True
    assert pi2_after["currentRevision"]["grandTotal"] == 5900.0
    assert client.get(f"/api/v1/crm/proforma-invoices/{pi2_id}/html", headers=auth_headers).status_code == 200
    assert client.get(f"/api/v1/crm/proforma-invoices/{pi_id}/html", headers=auth_headers).status_code == 200
