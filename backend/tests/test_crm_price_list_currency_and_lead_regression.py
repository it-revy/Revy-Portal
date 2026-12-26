import uuid
from datetime import date
from decimal import Decimal

import pytest
from app.core.database import SessionLocal
from app.crm.catalogue_model import BillingUnit, Currency, Service, ServiceCategory
from app.crm.quotation_schema import PriceListCreate, PriceListItemInput
from app.crm.quotation_service import QuotationManagementService


def _ensure_currencies_and_service(db):
    for code, name, symbol in [
        ("INR", "Indian Rupee", "₹"),
        ("USD", "US Dollar", "$"),
        ("EUR", "Euro", "€"),
    ]:
        curr = db.query(Currency).filter(Currency.code == code).first()
        if not curr:
            curr = Currency(code=code, name=name, symbol=symbol, is_active=True)
            db.add(curr)
    bu = db.query(BillingUnit).first()
    if not bu:
        bu = BillingUnit(code=f"UNIT_{uuid.uuid4().hex[:6]}", name="Per Unit", is_active=True)
        db.add(bu)
        db.flush()
    cat = db.query(ServiceCategory).first()
    if not cat:
        cat = ServiceCategory(code=f"CAT_{uuid.uuid4().hex[:6]}", name="Engineering", is_active=True)
        db.add(cat)
        db.flush()
    db.flush()
    inr = db.query(Currency).filter(Currency.code == "INR").first()
    svc = Service(
        service_code=f"SVC-INST-{uuid.uuid4().hex[:5].upper()}",
        name="Installation",
        category_id=cat.id,
        billing_unit_id=bu.id,
        currency_id=inr.id,
        standard_price=Decimal("9999.00"),
        is_active=True,
    )
    db.add(svc)
    db.commit()
    db.refresh(svc)
    return svc


def test_list_opportunities_api_no_lead_price_list_column_error(client, auth_headers):
    """Regression: GET /api/v1/crm/opportunities?limit=20 must succeed without leads_1.price_list_id error."""
    res = client.get("/api/v1/crm/opportunities?limit=20", headers=auth_headers)
    assert res.status_code == 200, res.text
    body = res.json()
    assert body["success"] is True
    assert "opportunities" in body


def test_time_based_price_list_opp_items_and_quotation_currency_flow(client, auth_headers, employee_headers):
    db = SessionLocal()
    try:
        svc = _ensure_currencies_and_service(db)
        usd_curr = db.query(Currency).filter(Currency.code == "USD").first()
        eur_curr = db.query(Currency).filter(Currency.code == "EUR").first()
        inr_curr = db.query(Currency).filter(Currency.code == "INR").first()
        qm = QuotationManagementService(db)

        base_year = 2100 + (int(uuid.uuid4().hex[:4], 16) % 6000)

        # 1. Date validation & overlap guard
        with pytest.raises(ValueError, match="End Date"):
            qm.create_price_list(
                PriceListCreate(
                    name=f"Invalid Dates {uuid.uuid4().hex[:5]}",
                    start_date=date(base_year, 4, 1),
                    end_date=date(base_year, 3, 1),
                    currency="INR",
                    is_active=True,
                    items=[PriceListItemInput(service_id=svc.id, rate=Decimal("1000.00"))],
                ),
                actor_id=None,
            )

        fy26 = qm.create_price_list(
            PriceListCreate(
                name=f"FY {base_year}-{base_year + 1} {uuid.uuid4().hex[:5]}",
                start_date=date(base_year, 4, 1),
                end_date=date(base_year + 1, 3, 31),
                currency="INR",
                currency_id=inr_curr.id,
                is_active=True,
                items=[PriceListItemInput(service_id=svc.id, rate=Decimal("15000.00"))],
            ),
            actor_id=None,
        )

        # Overlapping active INR price list rejected
        with pytest.raises(ValueError, match="overlaps"):
            qm.create_price_list(
                PriceListCreate(
                    name=f"Overlap {uuid.uuid4().hex[:5]}",
                    start_date=date(base_year, 6, 1),
                    end_date=date(base_year, 12, 31),
                    currency="INR",
                    is_active=True,
                    items=[PriceListItemInput(service_id=svc.id, rate=Decimal("16000.00"))],
                ),
                actor_id=None,
            )

        # Non-overlapping future Price List FY +1 succeeds
        fy27 = qm.create_price_list(
            PriceListCreate(
                name=f"FY {base_year + 1}-{base_year + 2} {uuid.uuid4().hex[:5]}",
                start_date=date(base_year + 1, 4, 1),
                end_date=date(base_year + 2, 3, 31),
                currency="INR",
                currency_id=inr_curr.id,
                is_active=True,
                items=[PriceListItemInput(service_id=svc.id, rate=Decimal("18000.00"))],
            ),
            actor_id=None,
        )

        usd_pl = qm.create_price_list(
            PriceListCreate(
                name=f"Intl USD {uuid.uuid4().hex[:5]}",
                start_date=date(base_year, 1, 1),
                end_date=date(base_year, 12, 31),
                currency="USD",
                currency_id=usd_curr.id,
                is_active=True,
                items=[PriceListItemInput(service_id=svc.id, rate=Decimal("250.00"))],
            ),
            actor_id=None,
        )
    finally:
        db.close()

    # 2. Lead (USD) -> Qualify -> New Account (USD) -> Opportunity (USD)
    lead_res = client.post(
        "/api/v1/crm/leads",
        headers=auth_headers,
        json={
            "leadName": f"USD Lead {uuid.uuid4().hex[:5]}",
            "leadSource": "Website",
            "businessArea": "Biogas",
            "contactPersonName": "Alice USD",
            "contactEmail": f"alice.{uuid.uuid4().hex[:6]}@example.com",
            "companyName": f"USD Bio Co {uuid.uuid4().hex[:6]}",
            "currencyId": usd_curr.id,
            "currency": "USD",
        },
    )
    assert lead_res.status_code == 201, lead_res.text
    lead_id = lead_res.json()["lead"]["id"]

    qual_res = client.post(
        f"/api/v1/crm/leads/{lead_id}/qualify",
        headers=auth_headers,
        json={
            "account": {"action": "create", "name": f"USD Bio Co {uuid.uuid4().hex[:6]}"},
            "contact": {"action": "create", "name": "Alice USD", "email": f"alice.{uuid.uuid4().hex[:6]}@example.com"},
        },
    )
    assert qual_res.status_code == 200, qual_res.text
    opp_usd = qual_res.json()["opportunity"]
    assert opp_usd["currency"] == "USD"
    assert opp_usd["account"]["currency"] == "USD"

    # 3. Existing Account (EUR) takes precedence over Lead (USD)
    acc_eur_res = client.post(
        "/api/v1/crm/accounts",
        headers=auth_headers,
        json={"name": f"EUR Account {uuid.uuid4().hex[:6]}", "currencyId": eur_curr.id, "currency": "EUR"},
    )
    assert acc_eur_res.status_code == 201, acc_eur_res.text
    acc_eur_id = acc_eur_res.json()["account"]["id"]

    lead_usd2 = client.post(
        "/api/v1/crm/leads",
        headers=auth_headers,
        json={
            "leadName": f"USD-to-EUR Lead {uuid.uuid4().hex[:5]}",
            "leadSource": "Website",
            "businessArea": "Biogas",
            "contactPersonName": "Bob EUR",
            "contactEmail": f"bob.{uuid.uuid4().hex[:6]}@example.com",
            "companyName": f"EUR Co {uuid.uuid4().hex[:6]}",
            "currencyId": usd_curr.id,
            "currency": "USD",
        },
    ).json()["lead"]["id"]

    qual_eur = client.post(
        f"/api/v1/crm/leads/{lead_usd2}/qualify",
        headers=auth_headers,
        json={
            "account": {"action": "reuse", "accountId": acc_eur_id},
            "contact": {"action": "create", "name": "Bob EUR", "email": f"bob.{uuid.uuid4().hex[:6]}@example.com"},
        },
    )
    assert qual_eur.status_code == 200, qual_eur.text
    opp_eur = qual_eur.json()["opportunity"]
    assert opp_eur["account"]["currency"] == "EUR"
    assert opp_eur["currency"] == "EUR"

    # 4. Opportunity with INR + FY 2026-27 Price List -> Item pricing = 2 * 15000 = 30000
    acc_inr_id = client.post(
        "/api/v1/crm/accounts",
        headers=auth_headers,
        json={"name": f"INR Account {uuid.uuid4().hex[:6]}", "currencyId": inr_curr.id, "currency": "INR"},
    ).json()["account"]["id"]
    opp_inr_res = client.post(
        "/api/v1/crm/opportunities",
        headers=auth_headers,
        json={
            "name": f"INR Opp {uuid.uuid4().hex[:5]}",
            "accountId": acc_inr_id,
            "priceListId": fy26["id"],
            "businessArea": "Biogas",
        },
    )
    assert opp_inr_res.status_code == 201, opp_inr_res.text
    opp_inr = opp_inr_res.json()["opportunity"]
    assert opp_inr["priceListId"] == fy26["id"]

    # Reject mismatched Price List currency (USD on INR Opportunity)
    bad_pl = client.put(
        f"/api/v1/crm/opportunities/{opp_inr['id']}",
        headers=auth_headers,
        json={"priceListId": usd_pl["id"]},
    )
    assert bad_pl.status_code in (400, 422)

    # Add Opportunity Item -> uses FY 2026-27 rate 15000.00
    item_res = client.post(
        f"/api/v1/crm/opportunities/{opp_inr['id']}/items",
        headers=auth_headers,
        json={"service_id": svc.id, "quantity": 2},
    )
    assert item_res.status_code == 201, item_res.text
    item = item_res.json()["item"]
    assert Decimal(str(item["unit_price"])) == Decimal("15000.0000")
    assert Decimal(str(item["total_price"])) == Decimal("30000.00")
    assert item["currency"] == "INR"

    # 5. Create Quotation from INR Opportunity -> inherits FY 2026-27 & INR & 30000.00
    q_res = client.post(
        "/api/v1/crm/quotation-management/quotations",
        headers=auth_headers,
        json={
            "opportunity_id": opp_inr["id"],
            "items": [{"service_id": svc.id, "quantity": 2}],
        },
    )
    assert q_res.status_code == 200, q_res.text
    q = q_res.json()["quotation"]
    assert q["currency"] == "INR"
    assert q["price_list_id"] == fy26["id"]
    assert Decimal(str(q["total_amount"])) == Decimal("30000.00")

    # Unauthorized employee cannot create Price List or Quotation
    unauth_pl = client.post(
        "/api/v1/crm/quotation-management/price-lists",
        headers=employee_headers,
        json={"name": "Unauthorized PL", "currency": "INR", "items": []},
    )
    assert unauth_pl.status_code == 403
    unauth_q = client.post(
        "/api/v1/crm/quotation-management/quotations",
        headers=employee_headers,
        json={"opportunity_id": opp_inr["id"], "items": [{"service_id": svc.id, "quantity": 1}]},
    )
    assert unauth_q.status_code == 403


def test_opportunity_listing_and_lead_details_edge_cases(client, auth_headers, employee_headers):
    """Regression: Opportunity listing (0/1/multi, relations, unassigned, summary) & Lead details (valid, 404, optional rels, RBAC)."""
    # 1. Zero records filter
    empty_res = client.get(
        f"/api/v1/crm/opportunities?search=__no_match_{uuid.uuid4().hex[:8]}__&limit=20",
        headers=auth_headers,
    )
    assert empty_res.status_code == 200
    assert empty_res.json()["opportunities"] == []
    assert empty_res.json()["totalCount"] == 0

    # 2. Lead without optional Account/Contact FKs + currency
    lead_min = client.post(
        "/api/v1/crm/leads",
        headers=auth_headers,
        json={
            "leadName": f"Minimal Lead {uuid.uuid4().hex[:5]}",
            "leadSource": "Website",
            "businessArea": "Biogas",
            "contactPersonName": "Solo Contact",
            "contactEmail": f"solo.{uuid.uuid4().hex[:6]}@example.com",
            "companyName": f"Solo Co {uuid.uuid4().hex[:6]}",
            "currency": "INR",
        },
    )
    assert lead_min.status_code == 201, lead_min.text
    min_lead_id = lead_min.json()["lead"]["id"]

    # Valid Lead details
    get_ok = client.get(f"/api/v1/crm/leads/{min_lead_id}", headers=auth_headers)
    assert get_ok.status_code == 200, get_ok.text
    assert get_ok.json()["lead"]["id"] == min_lead_id
    assert get_ok.json()["lead"]["currency"] == "INR"

    # Invalid Lead ID -> 404
    get_404 = client.get(f"/api/v1/crm/leads/{uuid.uuid4()}", headers=auth_headers)
    assert get_404.status_code == 404

    # Unauthorized employee -> 403
    get_403 = client.get(f"/api/v1/crm/leads/{min_lead_id}", headers=employee_headers)
    assert get_403.status_code == 403

    # 3. Unassigned Opportunity & Pipeline Summary
    acc_res = client.post(
        "/api/v1/crm/accounts",
        headers=auth_headers,
        json={"name": f"List Test Acc {uuid.uuid4().hex[:6]}", "currency": "INR"},
    )
    assert acc_res.status_code == 201
    acc_id = acc_res.json()["account"]["id"]
    opp_unassigned = client.post(
        "/api/v1/crm/opportunities",
        headers=auth_headers,
        json={"name": f"Unassigned Opp {uuid.uuid4().hex[:5]}", "accountId": acc_id, "businessArea": "WWT"},
    )
    assert opp_unassigned.status_code == 201, opp_unassigned.text

    list_res = client.get("/api/v1/crm/opportunities?limit=20", headers=auth_headers)
    assert list_res.status_code == 200, list_res.text
    assert list_res.json()["totalCount"] >= 1

    sum_res = client.get("/api/v1/crm/opportunities/pipeline-summary", headers=auth_headers)
    assert sum_res.status_code == 200, sum_res.text
    assert sum_res.json()["success"] is True
