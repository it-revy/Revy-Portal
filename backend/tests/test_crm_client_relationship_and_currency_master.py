import uuid
from decimal import Decimal
from app.core.database import SessionLocal
from app.crm.model import Account, Contact, Lead, Opportunity
from app.crm.catalogue_model import Currency


def _unique(prefix: str) -> str:
    return f"{prefix}-{uuid.uuid4().hex[:8]}"


def _create_lead(client, auth_headers, **overrides):
    payload = {
        "leadName": _unique("Lead"),
        "companyName": _unique("Company"),
        "firstName": "Asha",
        "lastName": "Patel",
        "contactEmail": f"{_unique('asha')}@example.com",
        "leadSource": "Website",
        "businessArea": "Biogas",
        **overrides,
    }
    res = client.post("/api/v1/crm/leads", json=payload, headers=auth_headers)
    assert res.status_code in (200, 201), res.text
    return res.json()["lead"]


def test_client_relationship_status_removed_from_leads_and_auto_determined_on_opportunity(
    client, auth_headers
):
    """
    Covers:
    1. Opportunity created with a newly created Account -> New (New – First time enquiry).
    2. Opportunity created using an existing Account -> Existing.
    3. Multiple Opportunities created for the same existing Account -> Existing.
    4. Editing an Opportunity does not incorrectly change its classification.
    5. Users cannot manually override the classification through the API.
    6. Lead APIs no longer expose clientStatus.
    """
    # 6. Lead APIs no longer expose clientStatus
    lead1 = _create_lead(client, auth_headers, clientStatus="Existing")
    assert "clientStatus" not in lead1

    get_lead_res = client.get(f"/api/v1/crm/leads/{lead1['id']}", headers=auth_headers)
    assert get_lead_res.status_code == 200
    assert "clientStatus" not in get_lead_res.json()["lead"]

    list_leads_res = client.get("/api/v1/crm/leads", headers=auth_headers)
    assert list_leads_res.status_code == 200
    for item in list_leads_res.json().get("leads", []):
        assert "clientStatus" not in item

    # 1. Qualify Lead with a newly created Account -> New – First time enquiry
    new_acc_name = _unique("NewBioTech")
    qualify_res_1 = client.post(
        f"/api/v1/crm/leads/{lead1['id']}/qualify",
        json={
            "account": {"action": "create", "name": new_acc_name},
            "contact": {"action": "create", "name": "Asha Patel"},
            "opportunityName": _unique("OppNew"),
            "clientStatus": "Existing",  # 5. Manual override attempt must be ignored
        },
        headers=auth_headers,
    )
    assert qualify_res_1.status_code == 200, qualify_res_1.text
    opp1 = qualify_res_1.json()["opportunity"]
    account_id = qualify_res_1.json()["account"]["id"]
    assert opp1["clientStatus"] == "New"
    assert opp1["clientStatusLabel"] == "New – First time enquiry"

    # 4. Editing Opportunity does not overwrite classification & 5. cannot override via PUT
    update_opp1 = client.put(
        f"/api/v1/crm/opportunities/{opp1['id']}",
        json={
            "name": f"{opp1['name']} Updated",
            "estimatedValue": 125000,
            "clientStatus": "Existing",  # Must be ignored
        },
        headers=auth_headers,
    )
    assert update_opp1.status_code == 200, update_opp1.text
    updated_opp1 = update_opp1.json()["opportunity"]
    assert updated_opp1["clientStatus"] == "New"
    assert updated_opp1["clientStatusLabel"] == "New – First time enquiry"

    # 2. Opportunity created using an existing Account (via Lead qualify) -> Existing
    lead2 = _create_lead(client, auth_headers)
    qualify_res_2 = client.post(
        f"/api/v1/crm/leads/{lead2['id']}/qualify",
        json={
            "account": {"action": "reuse", "accountId": account_id},
            "contact": {"action": "create", "name": "Ravi Verma"},
            "opportunityName": _unique("OppExisting"),
            "clientStatus": "New",  # Manual override attempt must be ignored
        },
        headers=auth_headers,
    )
    assert qualify_res_2.status_code == 200, qualify_res_2.text
    opp2 = qualify_res_2.json()["opportunity"]
    assert opp2["clientStatus"] == "Existing"
    assert opp2["clientStatusLabel"] == "Existing"

    # 3. Multiple Opportunities created for the same existing Account -> Existing
    opp3_res = client.post(
        "/api/v1/crm/opportunities",
        json={
            "name": _unique("DirectOpp"),
            "accountId": account_id,
            "businessArea": "Biogas",
            "clientStatus": "New",  # Manual override attempt must be ignored
        },
        headers=auth_headers,
    )
    assert opp3_res.status_code in (200, 201), opp3_res.text
    opp3 = opp3_res.json()["opportunity"]
    assert opp3["clientStatus"] == "Existing"
    assert opp3["clientStatusLabel"] == "Existing"

    # Editing opp2 or opp3 must preserve Existing
    update_opp2 = client.put(
        f"/api/v1/crm/opportunities/{opp2['id']}",
        json={"description": "Edited scope", "clientStatus": "New"},
        headers=auth_headers,
    )
    assert update_opp2.status_code == 200
    assert update_opp2.json()["opportunity"]["clientStatus"] == "Existing"


def test_currency_master_crud_validation_rbac_and_references(
    client, auth_headers, employee_headers
):
    """
    Covers all Currency Master requirements:
    1. Admin can create a currency.
    2. Non-admin users cannot create or modify currencies.
    3. Duplicate Currency Code is rejected.
    4. Missing required fields are rejected.
    5. Zero or negative exchange rates are rejected.
    6. Currency dropdowns load dynamically.
    7. Leads and Opportunities can reference currencies.
    8. Referenced currencies cannot be deleted.
    9. Updating an exchange rate does not change existing currency references.
    10. Existing CRM records remain intact (including records with currency_id=None).
    """
    # Ensure INR exists
    inr_res = client.post(
        "/api/v1/crm/catalogue/currencies",
        json={"code": "INR", "name": "Indian Rupee", "symbol": "₹", "exchangeRate": "1.0", "isDefault": True},
        headers=auth_headers,
    )
    assert inr_res.status_code in (200, 201, 409)

    # 2. Non-admin users cannot create, update, or delete currencies
    non_admin_create = client.post(
        "/api/v1/crm/catalogue/currencies",
        json={"code": "JPY", "name": "Japanese Yen", "symbol": "¥", "exchangeRate": "0.55"},
        headers=employee_headers,
    )
    assert non_admin_create.status_code == 403

    # 4. Missing required fields are rejected
    missing_symbol = client.post(
        "/api/v1/crm/catalogue/currencies",
        json={"code": "CAD", "name": "Canadian Dollar", "symbol": "   ", "exchangeRate": "61.5"},
        headers=auth_headers,
    )
    assert missing_symbol.status_code in (400, 422)

    missing_rate = client.post(
        "/api/v1/crm/catalogue/currencies",
        json={"code": "CAD", "name": "Canadian Dollar", "symbol": "C$"},
        headers=auth_headers,
    )
    assert missing_rate.status_code in (400, 422)

    # 5. Zero or negative exchange rates are rejected
    zero_rate = client.post(
        "/api/v1/crm/catalogue/currencies",
        json={"code": "CAD", "name": "Canadian Dollar", "symbol": "C$", "exchangeRate": "0"},
        headers=auth_headers,
    )
    assert zero_rate.status_code in (400, 422)

    neg_rate = client.post(
        "/api/v1/crm/catalogue/currencies",
        json={"code": "CAD", "name": "Canadian Dollar", "symbol": "C$", "exchangeRate": "-12.5"},
        headers=auth_headers,
    )
    assert neg_rate.status_code in (400, 422)

    # 1. Admin can create a currency (code normalized to uppercase, Decimal rate)
    code = f"T{uuid.uuid4().hex[:4].upper()}"
    create_res = client.post(
        "/api/v1/crm/catalogue/currencies",
        json={"code": f" {code.lower()} ", "name": "Test Dollar", "symbol": "T$", "exchangeRate": "84.125000"},
        headers=auth_headers,
    )
    assert create_res.status_code in (200, 201), create_res.text
    curr = create_res.json()["currency"]
    curr_id = curr["id"]
    assert curr["code"] == code
    assert Decimal(str(curr["exchangeRate"])) == Decimal("84.125000")

    # Non-admin cannot update or delete
    assert client.put(
        f"/api/v1/crm/catalogue/currencies/{curr_id}",
        json={"exchangeRate": "85.0"},
        headers=employee_headers,
    ).status_code == 403
    assert client.delete(
        f"/api/v1/crm/catalogue/currencies/{curr_id}",
        headers=employee_headers,
    ).status_code == 403

    # 3. Duplicate Currency Code is rejected
    dup_res = client.post(
        "/api/v1/crm/catalogue/currencies",
        json={"code": code.lower(), "name": "Duplicate", "symbol": "D$", "exchangeRate": "10.0"},
        headers=auth_headers,
    )
    assert dup_res.status_code == 409

    # 6. Currency dropdowns load dynamically
    list_res = client.get("/api/v1/crm/catalogue/currencies", headers=auth_headers)
    assert list_res.status_code == 200
    codes = [c["code"] for c in list_res.json()["currencies"]]
    assert code in codes

    # 7. Leads and Opportunities can reference currencies
    lead = _create_lead(client, auth_headers, currencyId=curr_id)
    assert lead["currencyId"] == curr_id
    assert lead["currency"] == code
    assert lead["currencyName"] == "Test Dollar"

    qualify_res = client.post(
        f"/api/v1/crm/leads/{lead['id']}/qualify",
        json={
            "account": {"action": "create", "name": _unique("CurrAcc")},
            "contact": {"action": "create", "name": "Test Contact"},
            "opportunityName": _unique("CurrOpp"),
        },
        headers=auth_headers,
    )
    assert qualify_res.status_code == 200, qualify_res.text
    opp = qualify_res.json()["opportunity"]
    assert opp["currencyId"] == curr_id
    assert opp["currency"] == code

    # 8. Referenced currencies cannot be deleted
    del_ref_res = client.delete(f"/api/v1/crm/catalogue/currencies/{curr_id}", headers=auth_headers)
    assert del_ref_res.status_code in (400, 409, 422), del_ref_res.text

    # 9. Updating an exchange rate does not change existing currency references
    upd_rate_res = client.put(
        f"/api/v1/crm/catalogue/currencies/{curr_id}",
        json={"exchangeRate": "86.750000"},
        headers=auth_headers,
    )
    assert upd_rate_res.status_code == 200
    lead_after = client.get(f"/api/v1/crm/leads/{lead['id']}", headers=auth_headers).json()["lead"]
    opp_after = client.get(f"/api/v1/crm/opportunities/{opp['id']}", headers=auth_headers).json()["opportunity"]
    assert lead_after["currencyId"] == curr_id
    assert lead_after["currency"] == code
    assert opp_after["currencyId"] == curr_id
    assert opp_after["currency"] == code

    # 10. Existing CRM records with currency_id=None remain intact and readable
    db = SessionLocal()
    try:
        legacy_lead = Lead(
            lead_id=_unique("L-HIST"),
            lead_name="Legacy Lead No Currency ID",
            company_name="Legacy Co",
            currency_id=None,
            currency="INR",
            business_area="Biogas",
        )
        db.add(legacy_lead)
        db.commit()
        db.refresh(legacy_lead)
        legacy_lead_id = legacy_lead.id
    finally:
        db.close()

    legacy_get = client.get(f"/api/v1/crm/leads/{legacy_lead_id}", headers=auth_headers)
    assert legacy_get.status_code == 200
    assert legacy_get.json()["lead"]["currencyId"] is None
    assert legacy_get.json()["lead"]["currency"] == "INR"

    # Unreferenced currency can be deleted cleanly
    temp_curr = client.post(
        "/api/v1/crm/catalogue/currencies",
        json={"code": f"U{uuid.uuid4().hex[:4].upper()}", "name": "Unused", "symbol": "U$", "exchangeRate": "12.0"},
        headers=auth_headers,
    ).json()["currency"]
    del_ok = client.delete(f"/api/v1/crm/catalogue/currencies/{temp_curr['id']}", headers=auth_headers)
    assert del_ok.status_code == 200


def test_lead_stores_contact_and_company_directly_without_creating_contact_or_account(
    client, auth_headers
):
    """
    Verifies:
    - Creating a Lead creates exactly one Lead record.
    - No Contact record is created automatically.
    - No Account record is created automatically.
    - All Contact and Company fields are saved in Lead columns.
    - Editing a Lead updates its own columns without creating Contact/Account records.
    - Lead details and listing return Lead-owned Contact and Company info.
    """
    db = SessionLocal()
    try:
        before_leads = db.query(Lead).count()
        before_contacts = db.query(Contact).count()
        before_accounts = db.query(Account).count()
    finally:
        db.close()

    lead_payload = {
        "leadName": _unique("DirectLead"),
        "leadSource": "Website",
        "businessArea": "Biogas",
        # Contact Information
        "contactPersonName": "Meera Kulkarni",
        "designation": "VP Operations",
        "contactEmail": f"{_unique('meera')}@example.com",
        "mobilePhone": "+91 98220 11111",
        "alternateMobile": "+91 98220 22222",
        # Company Information
        "companyName": _unique("DirectBioCorp"),
        "websiteLink": "https://directbio.example.com",
        "industry": "Distilleries",
        "companyEmail": "info@directbio.example.com",
        "companyPhone": "+91 20 4000 5000",
        "address": "Plot 17, Chakan MIDC",
        "city": "Pune",
        "state": "Maharashtra",
        "country": "India",
        "postalCode": "410501",
    }

    create_res = client.post("/api/v1/crm/leads", json=lead_payload, headers=auth_headers)
    assert create_res.status_code in (200, 201), create_res.text
    created = create_res.json()["lead"]
    lead_id = created["id"]

    assert created["accountId"] is None
    assert created["contactId"] is None
    assert created["contactPersonName"] == "Meera Kulkarni"
    assert created["designation"] == "VP Operations"
    assert created["jobTitle"] == "VP Operations"
    assert created["contactEmail"] == lead_payload["contactEmail"].lower()
    assert created["mobilePhone"] == "+91 98220 11111"
    assert created["alternateMobile"] == "+91 98220 22222"
    assert created["companyName"] == lead_payload["companyName"]
    assert created["websiteLink"] == "https://directbio.example.com"
    assert created["industry"] == "Distilleries"
    assert created["companyEmail"] == "info@directbio.example.com"
    assert created["companyPhone"] == "+91 20 4000 5000"
    assert created["businessPhone"] == "+91 20 4000 5000"
    assert created["address"] == "Plot 17, Chakan MIDC"
    assert created["location"] == "Plot 17, Chakan MIDC"
    assert created["city"] == "Pune"
    assert created["state"] == "Maharashtra"
    assert created["country"] == "India"
    assert created["postalCode"] == "410501"

    db = SessionLocal()
    try:
        assert db.query(Lead).count() == before_leads + 1
        assert db.query(Contact).count() == before_contacts
        assert db.query(Account).count() == before_accounts
        db_lead = db.query(Lead).filter(Lead.id == lead_id).first()
        assert db_lead is not None
        assert db_lead.contact_person_name == "Meera Kulkarni"
        assert db_lead.alternate_mobile == "+91 98220 22222"
        assert db_lead.city == "Pune"
        assert db_lead.state == "Maharashtra"
        assert db_lead.country == "India"
        assert db_lead.postal_code == "410501"
    finally:
        db.close()

    # Edit Lead and verify no Contact or Account is created
    edit_res = client.put(
        f"/api/v1/crm/leads/{lead_id}",
        json={
            "contactPersonName": "Meera Joshi",
            "alternateMobile": "+91 98220 33333",
            "city": "Nashik",
            "postalCode": "422001",
        },
        headers=auth_headers,
    )
    assert edit_res.status_code == 200, edit_res.text
    edited = edit_res.json()["lead"]
    assert edited["contactPersonName"] == "Meera Joshi"
    assert edited["alternateMobile"] == "+91 98220 33333"
    assert edited["city"] == "Nashik"
    assert edited["postalCode"] == "422001"
    assert edited["accountId"] is None
    assert edited["contactId"] is None

    db = SessionLocal()
    try:
        assert db.query(Contact).count() == before_contacts
        assert db.query(Account).count() == before_accounts
    finally:
        db.close()

    # Detail & Listing return Lead-owned values
    detail_res = client.get(f"/api/v1/crm/leads/{lead_id}", headers=auth_headers)
    assert detail_res.status_code == 200
    assert detail_res.json()["lead"]["city"] == "Nashik"

    list_res = client.get(f"/api/v1/crm/leads?search={lead_payload['companyName']}", headers=auth_headers)
    assert list_res.status_code == 200
    items = list_res.json()["leads"]
    assert any(l["id"] == lead_id and l["contactPersonName"] == "Meera Joshi" for l in items)
