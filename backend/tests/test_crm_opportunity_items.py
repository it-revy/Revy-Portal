import uuid
import sqlite3
from decimal import Decimal
import sqlalchemy as sa
from alembic.migration import MigrationContext
from alembic.operations import Operations
import importlib.util

from app.core.database import SessionLocal
from app.core.security import create_access_token
from app.users.model import User
from app.roles.model import Role, Permission
from app.crm.model import Account, Opportunity
from app.crm.catalogue_model import ServiceCategory, BillingUnit, Currency, Service
from app.crm.quotation_model import PriceList, PriceListItem, Quotation
from app.crm.quotation_service import QuotationManagementService
from app.crm.quotation_schema import PriceListCreate, PriceListItemInput, QuotationCreate, QuotationItemInput


def _setup_crm_data(db):
    suffix = uuid.uuid4().hex[:6].upper()
    cat = ServiceCategory(code=f"OI-CAT-{suffix}", name=f"OI Category {suffix}", prefix="OI")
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

    active_svc = Service(
        service_code=f"OI-ACT-{suffix}",
        name=f"Active Lab Service {suffix}",
        description="Active service description",
        category_id=cat.id,
        billing_unit_id=bu.id,
        currency_id=curr.id,
        standard_price=Decimal("2500.00"),
        is_active=True,
        is_deleted=False,
    )
    inactive_svc = Service(
        service_code=f"OI-INA-{suffix}",
        name=f"Inactive Lab Service {suffix}",
        description="Inactive service",
        category_id=cat.id,
        billing_unit_id=bu.id,
        currency_id=curr.id,
        standard_price=Decimal("1000.00"),
        is_active=False,
        is_deleted=False,
    )
    acc = Account(account_id=f"ACC-OI-{suffix}", name=f"OI Account {suffix}")
    db.add_all([active_svc, inactive_svc, acc])
    db.flush()

    opp1 = Opportunity(
        opportunity_id=f"OPP-OI1-{suffix}",
        name=f"Opportunity One {suffix}",
        account_id=acc.id,
        stage="Enquiry",
        status="Open",
        currency="INR",
    )
    opp2 = Opportunity(
        opportunity_id=f"OPP-OI2-{suffix}",
        name=f"Opportunity Two {suffix}",
        account_id=acc.id,
        stage="Enquiry",
        status="Open",
        currency="INR",
    )
    db.add_all([opp1, opp2])
    db.commit()
    return active_svc, inactive_svc, acc, opp1, opp2


def _make_user_headers(db, perm_names):
    suffix = uuid.uuid4().hex[:6]
    role = Role(code=f"OI_ROLE_{suffix}", name=f"OI_ROLE_{suffix}", description="Test role")
    db.add(role)
    db.flush()
    for pname in perm_names:
        perm = db.query(Permission).filter(Permission.code == pname).first()
        if not perm:
            perm = Permission(code=pname, name=pname, description=pname, module="CRM")
            db.add(perm)
            db.flush()
        role.permissions.append(perm)
    user = User(
        name=f"OI User {suffix}",
        username=f"oi_user_{suffix}",
        email=f"oi_user_{suffix}@revy.local",
        password_hash="not-needed",
        status="active",
    )
    user.roles.append(role)
    db.add(user)
    db.commit()
    token = create_access_token({"userId": user.id, "username": user.username, "activeRole": role.code})
    return {"Authorization": f"Bearer {token}"}


def test_opportunity_items_crud_isolation_and_quotation_independence(client, auth_headers):
    db = SessionLocal()
    try:
        active_svc, inactive_svc, acc, opp1, opp2 = _setup_crm_data(db)

        # Create an independent Quotation with Quotation Items on opp1 to prove zero coupling
        qm = QuotationManagementService(db)
        pl = qm.create_price_list(
            PriceListCreate(
                name=f"OI PL {uuid.uuid4().hex[:6]}",
                currency="INR",
                items=[PriceListItemInput(service_id=active_svc.id, rate=Decimal("3000.00"))],
            ),
            actor_id=None,
        )
        quote = qm.create_quotation(
            QuotationCreate(
                opportunity_id=opp1.id,
                account_id=acc.id,
                price_list_id=pl["id"],
                items=[QuotationItemInput(service_id=active_svc.id, quantity=Decimal("2"))],
            ),
            actor_id=None,
        )
        initial_quote_total = Decimal(str(quote["total_amount"]))
        initial_quote_items_count = len(quote["items"])
    finally:
        db.close()

    # 1. Empty Opportunity returns empty items list
    empty_res = client.get(f"/api/v1/crm/opportunities/{opp2.id}/items", headers=auth_headers)
    assert empty_res.status_code == 200, empty_res.text
    assert empty_res.json()["items"] == []

    # 2. Add Opportunity Item to opp1 (integer quantity >= 1)
    add_res = client.post(
        f"/api/v1/crm/opportunities/{opp1.id}/items",
        headers=auth_headers,
        json={
            "service_id": active_svc.id,
            "quantity": 3,
            "description": "Custom sample testing scope",
        },
    )
    assert add_res.status_code == 201, add_res.text
    created = add_res.json()["item"]
    assert created["opportunity_id"] == opp1.id
    assert created["service_id"] == active_svc.id
    assert created["service_name"] == active_svc.name
    assert created["service_code"] == active_svc.service_code
    assert created["billing_unit"] is not None
    assert created["quantity"] == 3
    assert created["description"] == "Custom sample testing scope"

    # 3. Retrieve items for opp1 and verify opp2 does NOT leak opp1's items
    list_opp1 = client.get(f"/api/v1/crm/opportunities/{opp1.id}/items", headers=auth_headers)
    assert list_opp1.status_code == 200
    assert len(list_opp1.json()["items"]) == 1

    list_opp2 = client.get(f"/api/v1/crm/opportunities/{opp2.id}/items", headers=auth_headers)
    assert list_opp2.status_code == 200
    assert list_opp2.json()["items"] == []

    # 4. Cross-Opportunity update/delete is rejected with 404
    cross_put = client.put(
        f"/api/v1/crm/opportunities/{opp2.id}/items/{created['id']}",
        headers=auth_headers,
        json={"quantity": 10},
    )
    assert cross_put.status_code == 404

    cross_del = client.delete(
        f"/api/v1/crm/opportunities/{opp2.id}/items/{created['id']}",
        headers=auth_headers,
    )
    assert cross_del.status_code == 404

    # 5. Update and delete item on opp1 without deleting Service Master
    # Decimal update rejected
    bad_upd = client.put(
        f"/api/v1/crm/opportunities/{opp1.id}/items/{created['id']}",
        headers=auth_headers,
        json={"quantity": 2.5},
    )
    assert bad_upd.status_code == 400
    assert "Quantity must be a whole number greater than zero." in bad_upd.text

    upd_res = client.put(
        f"/api/v1/crm/opportunities/{opp1.id}/items/{created['id']}",
        headers=auth_headers,
        json={"quantity": 5, "description": "Updated scope"},
    )
    assert upd_res.status_code == 200
    assert upd_res.json()["item"]["quantity"] == 5
    assert upd_res.json()["item"]["description"] == "Updated scope"

    del_res = client.delete(
        f"/api/v1/crm/opportunities/{opp1.id}/items/{created['id']}",
        headers=auth_headers,
    )
    assert del_res.status_code == 200

    # Verify Service Master still exists and Quotation Items were untouched
    db = SessionLocal()
    try:
        svc_still_exists = db.query(Service).filter(Service.id == active_svc.id).first()
        assert svc_still_exists is not None
        q_after = db.query(Quotation).filter(Quotation.id == quote["id"]).first()
        assert Decimal(str(q_after.total_amount)) == initial_quote_total
        assert len(q_after.items) == initial_quote_items_count
    finally:
        db.close()


def test_opportunity_items_validation_and_permissions(client, auth_headers):
    db = SessionLocal()
    try:
        active_svc, inactive_svc, acc, opp1, _ = _setup_crm_data(db)
        no_perm_headers = _make_user_headers(db, [])
        view_only_headers = _make_user_headers(db, ["crm.opportunity.view"])
    finally:
        db.close()

    # Invalid Opportunity ID
    assert client.get("/api/v1/crm/opportunities/non-existent-opp/items", headers=auth_headers).status_code == 404
    assert (
        client.post(
            "/api/v1/crm/opportunities/non-existent-opp/items",
            headers=auth_headers,
            json={"service_id": active_svc.id, "quantity": 1},
        ).status_code
        == 404
    )

    # Invalid Service ID
    assert (
        client.post(
            f"/api/v1/crm/opportunities/{opp1.id}/items",
            headers=auth_headers,
            json={"service_id": "non-existent-svc", "quantity": 1},
        ).status_code
        == 404
    )

    # Inactive Service rejected
    ina_res = client.post(
        f"/api/v1/crm/opportunities/{opp1.id}/items",
        headers=auth_headers,
        json={"service_id": inactive_svc.id, "quantity": 1},
    )
    assert ina_res.status_code in (400, 422)

    # Zero, negative, decimal, and invalid quantities rejected
    for bad_qty in [0, -2, 1.04, 2.5, 10.75, "2.5", "abc", ""]:
        q_res = client.post(
            f"/api/v1/crm/opportunities/{opp1.id}/items",
            headers=auth_headers,
            json={"service_id": active_svc.id, "quantity": bad_qty},
        )
        assert q_res.status_code == 400, f"Expected 400 for quantity={bad_qty!r}, got {q_res.status_code}"
        assert "Quantity must be a whole number greater than zero." in q_res.text

    # Over-length description rejected
    assert (
        client.post(
            f"/api/v1/crm/opportunities/{opp1.id}/items",
            headers=auth_headers,
            json={"service_id": active_svc.id, "quantity": 1, "description": "x" * 2001},
        ).status_code
        == 400
    )

    # Permissions enforced
    assert client.get(f"/api/v1/crm/opportunities/{opp1.id}/items", headers=no_perm_headers).status_code == 403
    assert client.get(f"/api/v1/crm/opportunities/{opp1.id}/items", headers=view_only_headers).status_code == 200
    assert (
        client.post(
            f"/api/v1/crm/opportunities/{opp1.id}/items",
            headers=view_only_headers,
            json={"service_id": active_svc.id, "quantity": 1},
        ).status_code
        == 403
    )


def test_opportunity_items_alembic_migration_upgrade_and_downgrade(tmp_path):
    db_file = tmp_path / "mig_test.db"
    engine = sa.create_engine(f"sqlite:///{db_file}")
    with engine.begin() as conn:
        conn.execute(sa.text("CREATE TABLE users (id VARCHAR(36) PRIMARY KEY)"))
        conn.execute(sa.text("CREATE TABLE crm_opportunities (id VARCHAR(36) PRIMARY KEY)"))
        conn.execute(sa.text("CREATE TABLE crm_services (id VARCHAR(36) PRIMARY KEY)"))

    spec = importlib.util.spec_from_file_location(
        "opp_items_mig",
        "backend/migrations/versions/b3c4d5e6f7a8_add_crm_opportunity_items_table.py",
    )
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)

    # Test upgrade & downgrade via Alembic Operations context
    with engine.begin() as conn:
        ctx = MigrationContext.configure(conn)
        with Operations.context(ctx):
            mod.upgrade()

    insp = sa.inspect(engine)
    assert "crm_opportunity_items" in insp.get_table_names()

    with engine.begin() as conn:
        ctx = MigrationContext.configure(conn)
        with Operations.context(ctx):
            mod.downgrade()

    insp_after = sa.inspect(engine)
    assert "crm_opportunity_items" not in insp_after.get_table_names()
