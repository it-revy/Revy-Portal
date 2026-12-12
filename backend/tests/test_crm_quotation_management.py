import uuid
from decimal import Decimal
from app.core.database import SessionLocal
from app.crm.model import Account, Opportunity
from app.crm.catalogue_model import (
    ServiceCategory,
    BillingUnit,
    Currency,
    Service,
)
from app.crm.quotation_service import QuotationManagementService
from app.crm.quotation_schema import (
    PriceListCreate,
    PriceListItemInput,
    QuotationCreate,
    QuotationItemInput,
    QuotationUpdate,
)


def _setup_prerequisites(db):
    suffix = uuid.uuid4().hex[:6].upper()
    cat = ServiceCategory(code=f"QT-CAT-{suffix}", name=f"Test Category {suffix}", prefix="QT")
    bu = db.query(BillingUnit).filter(BillingUnit.code == "SAMPLE").first()
    if not bu:
        bu = BillingUnit(code="SAMPLE", name="Per Sample")
        db.add(bu)
    curr = db.query(Currency).filter(Currency.code == "INR").first()
    if not curr:
        curr = Currency(code="INR", name="Indian Rupee", symbol="₹", is_default=True)
        db.add(curr)
    db.add(cat)
    db.flush()

    svc1 = Service(
        service_code=f"QT-S1-{suffix}",
        name="Biogas Methane Potential",
        description="Standard BMP assay",
        category_id=cat.id,
        billing_unit_id=bu.id,
        currency_id=curr.id,
        standard_price=Decimal("5000.00"),
    )
    svc2 = Service(
        service_code=f"QT-S2-{suffix}",
        name="COD Analysis",
        description="Chemical Oxygen Demand",
        category_id=cat.id,
        billing_unit_id=bu.id,
        currency_id=curr.id,
        standard_price=Decimal("1500.00"),
    )
    acc = Account(account_id=f"ACC-QT-{suffix}", name=f"GreenBio Corp {suffix}")
    db.add_all([svc1, svc2, acc])
    db.flush()

    opp = Opportunity(
        opportunity_id=f"OPP-QT-{suffix}",
        name=f"GreenBio Lab Testing {suffix}",
        account_id=acc.id,
        stage="Enquiry",
        status="Open",
        currency="INR",
    )
    db.add(opp)
    db.commit()
    return svc1, svc2, acc, opp


def test_price_list_and_independent_quotations_workflow():
    db = SessionLocal()
    try:
        svc1, svc2, acc, opp = _setup_prerequisites(db)
        qm = QuotationManagementService(db)

        # 1. Create Price List reusing existing Service Master
        pl_name = f"Standard INR {uuid.uuid4().hex[:6]}"
        pl = qm.create_price_list(
            PriceListCreate(
                name=pl_name,
                currency="INR",
                items=[
                    PriceListItemInput(service_id=svc1.id, rate=Decimal("4500.00")),
                    PriceListItemInput(service_id=svc2.id, rate=Decimal("1200.00")),
                ],
            ),
            actor_id=None,
        )
        assert pl["name"] == pl_name
        assert pl["currency"] == "INR"
        assert len(pl["items"]) == 2

        # 2. Create first independent Quotation referencing Opportunity + Account + Price List
        q1 = qm.create_quotation(
            QuotationCreate(
                opportunity_id=opp.id,
                account_id=acc.id,
                price_list_id=pl["id"],
                title="Initial Lab Proposal",
                items=[
                    QuotationItemInput(service_id=svc1.id, quantity=Decimal("2")),
                    QuotationItemInput(service_id=svc2.id, quantity=Decimal("3")),
                ],
            ),
            actor_id=None,
        )
        assert q1["quotation_id"].startswith("QT-")
        assert q1["opportunity_id"] == opp.id
        assert q1["account_id"] == acc.id
        assert Decimal(str(q1["items"][0]["rate"])) == Decimal("4500.0000")
        assert Decimal(str(q1["items"][0]["total_amount"])) == Decimal("9000.00")
        assert Decimal(str(q1["items"][1]["total_amount"])) == Decimal("3600.00")
        assert Decimal(str(q1["total_amount"])) == Decimal("12600.00")

        # 3. Multiple quotations can reference the same Opportunity
        q2 = qm.create_quotation(
            QuotationCreate(
                opportunity_id=opp.id,
                price_list_id=pl["id"],
                title="Follow-up Proposal",
                items=[QuotationItemInput(service_id=svc2.id, quantity=Decimal("5"))],
            ),
            actor_id=None,
        )
        assert q2["id"] != q1["id"]
        assert q2["quotation_id"] != q1["quotation_id"]
        assert q2["account_id"] == acc.id  # inherited from Opportunity
        assert Decimal(str(q2["total_amount"])) == Decimal("6000.00")

        # 4. Update quotation items and verify recalculation
        q1_updated = qm.update_quotation(
            q1["id"],
            QuotationUpdate(
                items=[QuotationItemInput(service_id=svc1.id, quantity=Decimal("4"))]
            ),
            actor_id=None,
        )
        assert Decimal(str(q1_updated["total_amount"])) == Decimal("18000.00")

        # 5. List quotations filtered by opportunity_id
        listing = qm.list_quotations(opportunity_id=opp.id)
        assert listing["total"] == 2
    finally:
        db.close()


def test_quotation_management_api_endpoints(client, auth_headers):
    db = SessionLocal()
    try:
        svc1, svc2, acc, opp = _setup_prerequisites(db)
    finally:
        db.close()

    pl_name = f"API Price List {uuid.uuid4().hex[:6]}"
    pl_res = client.post(
        "/api/v1/crm/quotation-management/price-lists",
        headers=auth_headers,
        json={
            "name": pl_name,
            "currency": "INR",
            "is_active": True,
            "items": [
                {"service_id": svc1.id, "rate": 3000.0, "is_active": True},
                {"service_id": svc2.id, "rate": 1000.0, "is_active": True},
            ],
        },
    )
    assert pl_res.status_code == 200, pl_res.text
    pl_id = pl_res.json()["price_list"]["id"]

    q_res = client.post(
        "/api/v1/crm/quotation-management/quotations",
        headers=auth_headers,
        json={
            "opportunity_id": opp.id,
            "account_id": acc.id,
            "price_list_id": pl_id,
            "title": "API Quotation Test",
            "items": [
                {"service_id": svc1.id, "quantity": 2},
                {"service_id": svc2.id, "quantity": 1},
            ],
        },
    )
    assert q_res.status_code == 200, q_res.text
    q_data = q_res.json()["quotation"]
    assert q_data["quotation_id"].startswith("QT-")
    assert Decimal(str(q_data["total_amount"])) == Decimal("7000.00")

    list_res = client.get(
        f"/api/v1/crm/quotation-management/quotations?opportunity_id={opp.id}",
        headers=auth_headers,
    )
    assert list_res.status_code == 200, list_res.text
    assert list_res.json()["total"] == 1
