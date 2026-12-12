import uuid
import importlib.util
import sqlalchemy as sa
from alembic.migration import MigrationContext
from alembic.operations import Operations

from app.core.database import SessionLocal
from app.core.security import create_access_token
from app.users.model import User
from app.roles.model import Role, Permission
from app.crm.model import Account, Contact, Opportunity
from app.crm.catalogue_model import Currency


def _make_user_headers(db, perm_names):
    suffix = uuid.uuid4().hex[:6]
    role = Role(code=f"OE_ROLE_{suffix}", name=f"OE_ROLE_{suffix}", description="Test role")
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
        name=f"OE User {suffix}",
        username=f"oe_user_{suffix}",
        email=f"oe_user_{suffix}@revy.local",
        password_hash="not-needed",
        status="active",
    )
    user.roles.append(role)
    db.add(user)
    db.commit()
    token = create_access_token({"userId": user.id, "username": user.username, "activeRole": role.code})
    return {"Authorization": f"Bearer {token}"}


def _seed_opp_and_contacts(db):
    suffix = uuid.uuid4().hex[:6].upper()
    inr = db.query(Currency).filter(Currency.code == "INR").first()
    if not inr:
        inr = Currency(code="INR", name="Indian Rupee", symbol="₹", exchange_rate=1.0, is_default=True, is_active=True)
        db.add(inr)
    usd = db.query(Currency).filter(Currency.code == "USD").first()
    if not usd:
        usd = Currency(code="USD", name="US Dollar", symbol="$", exchange_rate=83.5, is_default=False, is_active=True)
        db.add(usd)
    db.flush()

    acc = Account(account_id=f"ACC-OE-{suffix}", name=f"OE Account {suffix}", business_area="Biogas")
    db.add(acc)
    db.flush()

    c1 = Contact(
        contact_id=f"CON-OE1-{suffix}",
        name=f"Primary One {suffix}",
        first_name="Primary",
        last_name=f"One {suffix}",
        email=f"c1_{suffix.lower()}@revy.local",
        account_id=acc.id,
        is_active=True,
    )
    c2 = Contact(
        contact_id=f"CON-OE2-{suffix}",
        name=f"Secondary Two {suffix}",
        first_name="Secondary",
        last_name=f"Two {suffix}",
        email=f"c2_{suffix.lower()}@revy.local",
        account_id=acc.id,
        is_active=True,
    )
    c3 = Contact(
        contact_id=f"CON-OE3-{suffix}",
        name=f"Tertiary Three {suffix}",
        first_name="Tertiary",
        last_name=f"Three {suffix}",
        email=f"c3_{suffix.lower()}@revy.local",
        account_id=acc.id,
        is_active=True,
    )
    db.add_all([c1, c2, c3])
    db.flush()

    opp = Opportunity(
        opportunity_id=f"OPP-OE-{suffix}",
        name=f"OE Opp {suffix}",
        account_id=acc.id,
        contact_id=c1.id,
        business_area="Biogas",
        currency_id=inr.id,
        currency="INR",
        stage="Enquiry",
        status="Open",
    )
    db.add(opp)
    db.commit()
    return inr, usd, acc, c1, c2, c3, opp


def test_business_area_restricted_to_biogas_and_wwt(client, auth_headers):
    db = SessionLocal()
    try:
        inr, usd, acc, c1, c2, c3, opp = _seed_opp_and_contacts(db)
    finally:
        db.close()

    # Reject unsupported businessArea on create
    bad_create = client.post(
        "/api/v1/crm/opportunities",
        headers=auth_headers,
        json={
            "name": "Bad BA Opp",
            "accountId": acc.id,
            "contactId": c1.id,
            "businessArea": "Wastewater Treatment (WWT)",
        },
    )
    assert bad_create.status_code == 400

    bad_create2 = client.post(
        "/api/v1/crm/opportunities",
        headers=auth_headers,
        json={
            "name": "Bad BA Opp 2",
            "accountId": acc.id,
            "contactId": c1.id,
            "businessArea": "R&D Lab",
        },
    )
    assert bad_create2.status_code == 400

    # Accept WWT on create
    good_create = client.post(
        "/api/v1/crm/opportunities",
        headers=auth_headers,
        json={
            "name": "Valid WWT Opp",
            "accountId": acc.id,
            "contactId": c1.id,
            "businessArea": "WWT",
        },
    )
    assert good_create.status_code == 201, good_create.text
    assert good_create.json()["opportunity"]["businessArea"] == "WWT"

    # Reject unsupported businessArea on update
    bad_upd = client.put(
        f"/api/v1/crm/opportunities/{opp.id}",
        headers=auth_headers,
        json={"businessArea": "Other"},
    )
    assert bad_upd.status_code == 400


def test_editable_opportunity_details_contacts_currency_and_actual_close_date(client, auth_headers):
    db = SessionLocal()
    try:
        inr, usd, acc, c1, c2, c3, opp = _seed_opp_and_contacts(db)
        view_only_headers = _make_user_headers(db, ["crm.lead.view", "crm.opportunity.view"])
    finally:
        db.close()

    # Unauthorized user cannot update contacts or details
    unauth = client.put(
        f"/api/v1/crm/opportunities/{opp.id}",
        headers=view_only_headers,
        json={"contactId": c2.id, "additionalContactIds": [c3.id]},
    )
    assert unauth.status_code == 403

    # Update details: title, businessArea, expectedCloseDate, actualCloseDate, currencyId (USD), estimatedValue, description, contacts
    upd = client.put(
        f"/api/v1/crm/opportunities/{opp.id}",
        headers=auth_headers,
        json={
            "name": "Updated Opportunity Title",
            "businessArea": "WWT",
            "expectedCloseDate": "2027-01-15",
            "actualCloseDate": "2026-12-20",
            "currencyId": usd.id,
            "estimatedValue": 125000.50,
            "description": "Updated technical scope",
            "contactId": c2.id,
            "additionalContactIds": [c1.id, c2.id, c3.id, c1.id],  # includes primary c2 & duplicate c1
        },
    )
    assert upd.status_code == 200, upd.text
    data = upd.json()["opportunity"]
    assert data["name"] == "Updated Opportunity Title"
    assert data["businessArea"] == "WWT"
    assert data["expectedCloseDate"].startswith("2027-01-15")
    assert data["actualCloseDate"].startswith("2026-12-20")
    assert data["currencyId"] == usd.id
    assert data["currency"] == "USD"
    assert data["currencySymbol"] == "$"
    assert data["estimatedValue"] == 125000.5
    assert data["description"] == "Updated technical scope"
    assert data["contactId"] == c2.id
    # Primary contact c2 excluded & duplicates removed
    assert sorted(data["additionalContactIds"]) == sorted([c1.id, c3.id])

    # Clearing expectedCloseDate does NOT auto-populate actualCloseDate when open
    upd2 = client.put(
        f"/api/v1/crm/opportunities/{opp.id}",
        headers=auth_headers,
        json={"expectedCloseDate": "2027-02-01", "actualCloseDate": None, "additionalContactIds": []},
    )
    assert upd2.status_code == 200, upd2.text
    data2 = upd2.json()["opportunity"]
    assert data2["actualCloseDate"] is None
    assert data2["additionalContactIds"] == []


def test_currency_master_exchange_rate_and_duplicate_validation(client, auth_headers):
    suffix = uuid.uuid4().hex[:4].upper()
    code = f"T{suffix}"[:5]

    # Negative / zero exchange rate rejected
    bad_rate = client.post(
        "/api/v1/crm/catalogue/currencies",
        headers=auth_headers,
        json={"code": code, "name": "Test Currency", "symbol": "T", "exchangeRate": 0},
    )
    assert bad_rate.status_code == 400

    # Valid currency creation
    good = client.post(
        "/api/v1/crm/catalogue/currencies",
        headers=auth_headers,
        json={"code": code, "name": "Test Currency", "symbol": "T", "exchangeRate": 42.25},
    )
    assert good.status_code == 200, good.text
    assert float(good.json()["currency"]["exchangeRate"]) == 42.25

    # Duplicate currency code rejected
    dup = client.post(
        "/api/v1/crm/catalogue/currencies",
        headers=auth_headers,
        json={"code": code, "name": "Duplicate Currency", "symbol": "D", "exchangeRate": 10.0},
    )
    assert dup.status_code == 409


def test_opportunity_currency_contacts_and_business_area_migration(tmp_path):
    db_file = tmp_path / "mig_oe_test.db"
    engine = sa.create_engine(f"sqlite:///{db_file}")
    with engine.begin() as conn:
        conn.execute(sa.text("CREATE TABLE contacts (id VARCHAR(36) PRIMARY KEY)"))
        conn.execute(
            sa.text(
                "CREATE TABLE crm_currencies ("
                "id VARCHAR(36) PRIMARY KEY, code VARCHAR(10) NOT NULL, name VARCHAR(100) NOT NULL, "
                "symbol VARCHAR(10) NOT NULL, is_default BOOLEAN NOT NULL, is_active BOOLEAN NOT NULL, "
                "created_at DATETIME, updated_at DATETIME)"
            )
        )
        conn.execute(
            sa.text(
                "CREATE TABLE crm_opportunities ("
                "id VARCHAR(36) PRIMARY KEY, business_area VARCHAR(50), currency VARCHAR(10) NOT NULL)"
            )
        )
        conn.execute(
            sa.text(
                "INSERT INTO crm_currencies (id, code, name, symbol, is_default, is_active) "
                "VALUES ('curr-inr', 'INR', 'Indian Rupee', '₹', 1, 1)"
            )
        )
        conn.execute(
            sa.text(
                "INSERT INTO crm_opportunities (id, business_area, currency) "
                "VALUES ('opp-1', 'Wastewater Treatment (WWT)', 'INR'), ('opp-2', 'Biogas', 'USD')"
            )
        )

    spec = importlib.util.spec_from_file_location(
        "oe_mig",
        "backend/migrations/versions/d5e6f7a8b9c0_crm_opportunity_currency_contacts_and_business_area.py",
    )
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)

    with engine.begin() as conn:
        ctx = MigrationContext.configure(conn)
        with Operations.context(ctx):
            mod.upgrade()

    with engine.begin() as conn:
        rows = conn.execute(sa.text("SELECT id, business_area, currency, currency_id FROM crm_opportunities ORDER BY id")).fetchall()
        assert rows[0][1] == "WWT"
        assert rows[0][3] == "curr-inr"
        assert rows[1][1] == "Biogas"
        assert rows[1][3] is not None  # USD auto-created in crm_currencies and linked

    insp = sa.inspect(engine)
    assert "crm_opportunity_additional_contacts" in insp.get_table_names()

    with engine.begin() as conn:
        ctx = MigrationContext.configure(conn)
        with Operations.context(ctx):
            mod.downgrade()

    insp_after = sa.inspect(engine)
    assert "crm_opportunity_additional_contacts" not in insp_after.get_table_names()
