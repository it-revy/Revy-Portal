import os
import sys
import uuid
from datetime import datetime, timezone

os.environ["TESTING"] = "1"
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from app.core.database import SessionLocal
from app.audit.model import AuditLog
from app.crm.model import Opportunity, OpportunityQuotation
from tests.test_phase3_commercial_and_security import (
    _create_account_and_opportunity,
    _ensure_role_and_module_metadata,
    _provision_user,
    _seed_catalogue_and_tax,
    client,
)


def _draft_payload(seed, ref_name="Remediation Draft"):
    return {
        "referenceName": ref_name,
        "selectedAddressType": "BILLING",
        "kindAttentionTitle": "Mr.",
        "kindAttentionName": "Remediation Reviewer",
        "currency": "INR",
        "items": [
            {
                "srNo": 1,
                "itemType": "SERVICE",
                "serviceId": seed["service_id"],
                "quantity": 2,
                "unitPrice": 1000.0,
            }
        ],
    }


def test_legacy_catalogue_quotation_item_routes_retired():
    _ensure_role_and_module_metadata()
    seed = _seed_catalogue_and_tax()
    sales_mgr_hdrs, _ = _provision_user(
        "rem_retire_mgr",
        global_roles=["EMPLOYEE"],
        module_roles=[("CRM", "CRM_SALES_MANAGER")],
    )
    r_post = client.post(
        "/api/v1/crm/catalogue/quotations/nonexistent-q/items",
        json={"itemType": "SERVICE", "serviceId": seed["service_id"], "quantity": 1},
        headers=sales_mgr_hdrs,
    )
    assert r_post.status_code == 403
    assert r_post.json().get("error_code") == "ROUTE_RETIRED"

    r_del = client.delete(
        "/api/v1/crm/catalogue/quotations/nonexistent-q/items/nonexistent-item",
        headers=sales_mgr_hdrs,
    )
    assert r_del.status_code == 403
    assert r_del.json().get("error_code") == "ROUTE_RETIRED"


def test_rbac_coordinator_account_create_exec_coord_activate_and_director_settings():
    _ensure_role_and_module_metadata()
    seed = _seed_catalogue_and_tax()
    _, opp_id = _create_account_and_opportunity()

    coord_hdrs, _ = _provision_user(
        "rem_sales_coord",
        global_roles=["EMPLOYEE"],
        module_roles=[("CRM", "CRM_SALES_COORDINATOR")],
    )
    exec_hdrs, _ = _provision_user(
        "rem_sales_exec",
        global_roles=["EMPLOYEE"],
        module_roles=[("CRM", "CRM_SALES_EXECUTIVE")],
    )
    director_hdrs, _ = _provision_user(
        "rem_director_only",
        global_roles=["DIRECTOR"],
        module_roles=[],
    )
    sales_mgr_hdrs, _ = _provision_user(
        "rem_sales_mgr",
        global_roles=["EMPLOYEE"],
        module_roles=[("CRM", "CRM_SALES_MANAGER")],
    )

    # 1. CRM_SALES_COORDINATOR must be allowed to create Accounts (DEC-06)
    acc_res = client.post(
        "/api/v1/crm/accounts",
        json={
            "name": f"Coord Created Co {uuid.uuid4().hex[:6]}",
            "officePlotNumber": "Plot 9",
            "streetAddress": "Industrial Estate",
            "city": "Vadodara",
            "state": "Gujarat",
            "pinCode": "390001",
            "country": "India",
        },
        headers=coord_hdrs,
    )
    assert acc_res.status_code == 201, acc_res.text

    # 2. CRM_SALES_COORDINATOR creates Draft, activates (200) and deactivates (200)
    q1_res = client.post(
        f"/api/v1/crm/opportunities/{opp_id}/quotations",
        json=_draft_payload(seed, "Coord Lifecycle V1"),
        headers=coord_hdrs,
    )
    assert q1_res.status_code == 201, q1_res.text
    q1_id = q1_res.json()["quotation"]["id"]

    act_coord = client.post(
        f"/api/v1/crm/quotations/{q1_id}/activate",
        json={
            "idempotencyKey": uuid.uuid4().hex,
            "taxType": "INTRA_STATE",
            "taxConfigurationId": seed["intra_tax_id"],
        },
        headers=coord_hdrs,
    )
    assert act_coord.status_code == 200, act_coord.text
    pi1_id = act_coord.json()["proformaInvoiceId"]

    deact_coord = client.post(
        f"/api/v1/crm/quotations/{q1_id}/deactivate",
        json={"reason": "Coordinator deactivation check"},
        headers=coord_hdrs,
    )
    assert deact_coord.status_code == 200, deact_coord.text

    # 3. CRM_SALES_EXECUTIVE clones V2, activates (200) and deactivates (200)
    q2_res = client.post(
        f"/api/v1/crm/quotations/{q1_id}/versions",
        headers=exec_hdrs,
    )
    assert q2_res.status_code == 201, q2_res.text
    q2_id = q2_res.json()["quotation"]["id"]

    act_exec = client.post(
        f"/api/v1/crm/quotations/{q2_id}/activate",
        json={
            "idempotencyKey": uuid.uuid4().hex,
            "taxType": "INTRA_STATE",
            "taxConfigurationId": seed["intra_tax_id"],
        },
        headers=exec_hdrs,
    )
    assert act_exec.status_code == 200, act_exec.text

    deact_exec = client.post(
        f"/api/v1/crm/quotations/{q2_id}/deactivate",
        json={"reason": "Executive deactivation check"},
        headers=exec_hdrs,
    )
    assert deact_exec.status_code == 200, deact_exec.text

    # 4. Executive / Coordinator cannot reconcile-deactivate orphaned PI or view CRM audit logs
    assert (
        client.post(
            f"/api/v1/crm/proforma-invoices/{pi1_id}/reconcile-deactivate",
            json={"reason": "Should fail"},
            headers=coord_hdrs,
        ).status_code
        == 403
    )
    assert (
        client.post(
            f"/api/v1/crm/proforma-invoices/{pi1_id}/reconcile-deactivate",
            json={"reason": "Should fail"},
            headers=exec_hdrs,
        ).status_code
        == 403
    )
    assert client.get("/api/v1/crm/audit-logs", headers=coord_hdrs).status_code == 403
    assert client.get("/api/v1/crm/audit-logs", headers=exec_hdrs).status_code == 403

    # 5. DIRECTOR (Global Admin) can update Company Settings, ordinary Sales Manager cannot, Director without CRM_ADMIN still 403 on CRM Audit Logs
    set_dir = client.put(
        "/api/v1/crm/company-settings",
        json={"tagline": "Environmental Innovation Updated By Director"},
        headers=director_hdrs,
    )
    assert set_dir.status_code == 200, set_dir.text
    assert set_dir.json()["tagline"] == "Environmental Innovation Updated By Director"

    set_mgr = client.put(
        "/api/v1/crm/company-settings",
        json={"tagline": "Unauthorized"},
        headers=sales_mgr_hdrs,
    )
    assert set_mgr.status_code == 403
    assert client.get("/api/v1/crm/audit-logs", headers=director_hdrs).status_code == 403


def test_tc_act_02_active_quotation_without_active_pi():
    """
    TC-ACT-02: Seed an Opportunity with an Activated (is_active=True) quotation
    and ZERO active PIs, then attempt to activate Draft V2.
    Must return 409 ACTIVE_QUOTATION_EXISTS with resolutionMode='DEACTIVATE_QUOTATION'
    and all activePi* fields None, followed by explicit two-step deactivation + activation.
    """
    _ensure_role_and_module_metadata()
    seed = _seed_catalogue_and_tax()
    _, opp_id = _create_account_and_opportunity()
    sales_mgr_hdrs, user_id = _provision_user(
        "rem_tc_act_02_mgr",
        global_roles=["EMPLOYEE"],
        module_roles=[("CRM", "CRM_SALES_MANAGER")],
    )

    # Create Draft V2 via API first
    d_res = client.post(
        f"/api/v1/crm/opportunities/{opp_id}/quotations",
        json=_draft_payload(seed, "Draft V1 Before Legacy Active"),
        headers=sales_mgr_hdrs,
    )
    assert d_res.status_code == 201
    q_draft_id = d_res.json()["quotation"]["id"]

    # Seed legacy Activated quotation V0 on same Opp with NO active PI
    db = SessionLocal()
    try:
        q_legacy_id = str(uuid.uuid4())
        q_legacy = OpportunityQuotation(
            id=q_legacy_id,
            opportunity_id=opp_id,
            quotation_number=f"QT-ACT02-{uuid.uuid4().hex[:6]}",
            revision_number=99,
            version="V99",
            title="Legacy Activated Without PI",
            reference_name="Legacy Activated Without PI",
            status="Activated",
            is_active=True,
            currency="INR",
            activated_at=datetime.now(timezone.utc),
            activated_by_id=user_id,
        )
        db.add(q_legacy)
        db.commit()
        q_legacy_num = q_legacy.quotation_number
    finally:
        db.close()

    # Attempt activation of Draft V1 -> 409 ACTIVE_QUOTATION_EXISTS with activePi* all None
    conf_res = client.post(
        f"/api/v1/crm/quotations/{q_draft_id}/activate",
        json={
            "idempotencyKey": uuid.uuid4().hex,
            "taxType": "INTRA_STATE",
            "taxConfigurationId": seed["intra_tax_id"],
        },
        headers=sales_mgr_hdrs,
    )
    assert conf_res.status_code == 409, conf_res.text
    body = conf_res.json()
    assert body["error_code"] == "ACTIVE_QUOTATION_EXISTS"
    assert body["resolutionMode"] == "DEACTIVATE_QUOTATION"
    assert body["activeQuotationId"] == q_legacy_id
    assert body["activeQuotationNumber"] == q_legacy_num
    assert body["activeVersion"] == "V99"
    assert body["activePiId"] is None
    assert body["activePiNumber"] is None
    assert body["activePiStatus"] is None
    assert body["activePiLifecycleOrigin"] is None

    # Explicit Transaction 1: Deactivate legacy active quotation (no PI touched)
    deact_res = client.post(
        f"/api/v1/crm/quotations/{q_legacy_id}/deactivate",
        json={},
        headers=sales_mgr_hdrs,
    )
    assert deact_res.status_code == 200, deact_res.text
    assert deact_res.json()["quotation"]["deactivationReason"] == "Deactivated by user"

    # Explicit Transaction 2: Activate Draft -> succeeds and issues PI
    act_res = client.post(
        f"/api/v1/crm/quotations/{q_draft_id}/activate",
        json={
            "idempotencyKey": uuid.uuid4().hex,
            "taxType": "INTRA_STATE",
            "taxConfigurationId": seed["intra_tax_id"],
        },
        headers=sales_mgr_hdrs,
    )
    assert act_res.status_code == 200, act_res.text
    assert act_res.json()["piNumber"].startswith("REVY/PI/")


def test_uq02_optional_activation_discount_validation_and_snapshot():
    _ensure_role_and_module_metadata()
    seed = _seed_catalogue_and_tax()
    _, opp_id = _create_account_and_opportunity()
    sales_exec_hdrs, _ = _provision_user(
        "rem_uq02_exec",
        global_roles=["EMPLOYEE"],
        module_roles=[("CRM", "CRM_SALES_EXECUTIVE")],
    )

    q_res = client.post(
        f"/api/v1/crm/opportunities/{opp_id}/quotations",
        json=_draft_payload(seed, "UQ-02 Discount Test"),
        headers=sales_exec_hdrs,
    )
    assert q_res.status_code == 201
    q = q_res.json()["quotation"]
    q_id = q["id"]
    item_id = q["items"][0]["id"]
    # DEC-03: Draft carries 0.00 discount & 0.00 tax
    assert float(q["discountAmount"]) == 0.0
    assert float(q["totalTax"]) == 0.0
    assert float(q["subtotal"]) == 2000.0

    # Reject negative discount (400 VALIDATION_ERROR / 422 Pydantic)
    neg_res = client.post(
        f"/api/v1/crm/quotations/{q_id}/activate",
        json={
            "idempotencyKey": uuid.uuid4().hex,
            "taxType": "INTRA_STATE",
            "taxConfigurationId": seed["intra_tax_id"],
            "itemDiscounts": [{"quotationItemId": item_id, "discountAmount": -10.0}],
        },
        headers=sales_exec_hdrs,
    )
    assert neg_res.status_code in (400, 422)

    # Reject discount exceeding gross line total (2000.00) -> 400/422, remains Draft
    over_res = client.post(
        f"/api/v1/crm/quotations/{q_id}/activate",
        json={
            "idempotencyKey": uuid.uuid4().hex,
            "taxType": "INTRA_STATE",
            "taxConfigurationId": seed["intra_tax_id"],
            "itemDiscounts": [{"quotationItemId": item_id, "discountAmount": 2500.0}],
        },
        headers=sales_exec_hdrs,
    )
    assert over_res.status_code in (400, 422)
    assert client.get(f"/api/v1/crm/quotations/{q_id}", headers=sales_exec_hdrs).json()["quotation"]["status"] == "Draft"

    # Valid activation discount: 500.00 off 2000.00 gross = 1500.00 taxable, 18% GST = 270.00 (135 CGST + 135 SGST), grandTotal = 1770.00
    act_res = client.post(
        f"/api/v1/crm/quotations/{q_id}/activate",
        json={
            "idempotencyKey": uuid.uuid4().hex,
            "taxType": "INTRA_STATE",
            "taxConfigurationId": seed["intra_tax_id"],
            "itemDiscounts": [{"quotationItemId": item_id, "discountAmount": 500.0}],
        },
        headers=sales_exec_hdrs,
    )
    assert act_res.status_code == 200, act_res.text
    act_q = act_res.json()["quotation"]
    pi_id = act_res.json()["proformaInvoiceId"]
    assert float(act_q["discountAmount"]) == 500.0
    assert float(act_q["subtotal"]) == 1500.0
    assert float(act_q["cgstAmount"]) == 135.0
    assert float(act_q["sgstAmount"]) == 135.0
    assert float(act_q["totalTax"]) == 270.0
    assert float(act_q["amount"]) == 1770.0

    # Verify PI revision & HTML snapshot preserve exact discount and discounted totals
    pi_detail = client.get(f"/api/v1/crm/proforma-invoices/{pi_id}", headers=sales_exec_hdrs).json()["proformaInvoice"]
    rev = pi_detail["currentRevision"]
    assert float(rev["discountAmount"]) == 500.0
    assert float(rev["subtotal"]) == 1500.0
    assert float(rev["grandTotal"]) == 1770.0
    assert rev["financialSnapshot"]["discount_amount"] == "500.00"

    html_res = client.get(f"/api/v1/crm/proforma-invoices/{pi_id}/html", headers=sales_exec_hdrs)
    assert html_res.status_code == 200
    assert "500.00" in html_res.text
    assert "1,770.00" in html_res.text


def test_uq03_optional_deactivation_reason_default_and_audit():
    _ensure_role_and_module_metadata()
    seed = _seed_catalogue_and_tax()
    _, opp_id = _create_account_and_opportunity()
    crm_admin_hdrs, _ = _provision_user(
        "rem_uq03_admin",
        global_roles=["EMPLOYEE"],
        module_roles=[("CRM", "CRM_ADMIN")],
    )

    q_res = client.post(
        f"/api/v1/crm/opportunities/{opp_id}/quotations",
        json=_draft_payload(seed, "UQ-03 Default Reason Quote"),
        headers=crm_admin_hdrs,
    )
    q_id = q_res.json()["quotation"]["id"]
    act_res = client.post(
        f"/api/v1/crm/quotations/{q_id}/activate",
        json={
            "idempotencyKey": uuid.uuid4().hex,
            "taxType": "INTRA_STATE",
            "taxConfigurationId": seed["intra_tax_id"],
        },
        headers=crm_admin_hdrs,
    )
    pi_id = act_res.json()["proformaInvoiceId"]

    # Omit reason ({} or {"reason": None}) -> defaults to "Deactivated by user"
    deact_res = client.post(
        f"/api/v1/crm/quotations/{q_id}/deactivate",
        json={"reason": None},
        headers=crm_admin_hdrs,
    )
    assert deact_res.status_code == 200, deact_res.text
    assert deact_res.json()["quotation"]["deactivationReason"] == "Deactivated by user"

    pi_after = client.get(f"/api/v1/crm/proforma-invoices/{pi_id}", headers=crm_admin_hdrs).json()["proformaInvoice"]
    assert pi_after["isActive"] is False
    assert pi_after["status"] == "Issued"

    # Audit log stores default reason
    db = SessionLocal()
    try:
        aud = (
            db.query(AuditLog)
            .filter(AuditLog.action == "CRM_QUOTATION_DEACTIVATED", AuditLog.target_record_id == q_id)
            .first()
        )
        assert aud is not None
        assert aud.reason == "Deactivated by user"
    finally:
        db.close()


def test_commercial_workspace_pi_status_filters_active_and_issued():
    _ensure_role_and_module_metadata()
    seed = _seed_catalogue_and_tax()
    sales_mgr_hdrs, _ = _provision_user(
        "rem_ws_filter_mgr",
        global_roles=["EMPLOYEE"],
        module_roles=[("CRM", "CRM_SALES_MANAGER")],
    )

    # Opp A: Only a deactivated/superseded Issued PI
    _, opp_a_id = _create_account_and_opportunity()
    qa_id = client.post(
        f"/api/v1/crm/opportunities/{opp_a_id}/quotations",
        json=_draft_payload(seed, "WS Filter Superseded"),
        headers=sales_mgr_hdrs,
    ).json()["quotation"]["id"]
    client.post(
        f"/api/v1/crm/quotations/{qa_id}/activate",
        json={"idempotencyKey": uuid.uuid4().hex, "taxType": "INTRA_STATE", "taxConfigurationId": seed["intra_tax_id"]},
        headers=sales_mgr_hdrs,
    )
    client.post(f"/api/v1/crm/quotations/{qa_id}/deactivate", json={}, headers=sales_mgr_hdrs)

    # Opp B: Only an Active PI
    _, opp_b_id = _create_account_and_opportunity()
    qb_id = client.post(
        f"/api/v1/crm/opportunities/{opp_b_id}/quotations",
        json=_draft_payload(seed, "WS Filter Active"),
        headers=sales_mgr_hdrs,
    ).json()["quotation"]["id"]
    client.post(
        f"/api/v1/crm/quotations/{qb_id}/activate",
        json={"idempotencyKey": uuid.uuid4().hex, "taxType": "INTRA_STATE", "taxConfigurationId": seed["intra_tax_id"]},
        headers=sales_mgr_hdrs,
    )

    # status=ACTIVE includes Opp B, excludes Opp A
    active_res = client.get(
        "/api/v1/crm/commercial/opportunities?tab=invoices&status=ACTIVE&pageSize=100",
        headers=sales_mgr_hdrs,
    )
    assert active_res.status_code == 200
    active_ids = {r["id"] for r in active_res.json()["opportunities"]}
    assert opp_b_id in active_ids
    assert opp_a_id not in active_ids

    # status=ISSUED (Superseded) includes Opp A with supersededPi populated, excludes Opp B
    issued_res = client.get(
        "/api/v1/crm/commercial/opportunities?tab=invoices&status=ISSUED&pageSize=100",
        headers=sales_mgr_hdrs,
    )
    assert issued_res.status_code == 200
    issued_rows = {r["id"]: r for r in issued_res.json()["opportunities"]}
    assert opp_a_id in issued_rows
    assert opp_b_id not in issued_rows
    assert issued_rows[opp_a_id]["supersededPi"] is not None
    assert issued_rows[opp_a_id]["supersededPi"]["isActive"] is False
    assert issued_rows[opp_a_id]["supersededPi"]["status"] == "Issued"


def test_opportunity_reopen_pi_issued_stage_and_rbac():
    _ensure_role_and_module_metadata()
    _, opp_id = _create_account_and_opportunity()
    crm_admin_hdrs, _ = _provision_user(
        "rem_reopen_admin",
        global_roles=["EMPLOYEE"],
        module_roles=[("CRM", "CRM_ADMIN")],
    )
    sales_mgr_hdrs, _ = _provision_user(
        "rem_reopen_mgr",
        global_roles=["EMPLOYEE"],
        module_roles=[("CRM", "CRM_SALES_MANAGER")],
    )

    # Close opportunity Won (keep current stage 'Enquiry' since manual stage jumps are disabled)
    win_res = client.post(
        f"/api/v1/crm/opportunities/{opp_id}/stage",
        json={"newStage": "Enquiry", "status": "Won", "wonReason": "PO signed"},
        headers=crm_admin_hdrs,
    )
    assert win_res.status_code == 200, win_res.text

    # Sales Manager still 403 on reopen
    mgr_reopen = client.post(
        f"/api/v1/crm/opportunities/{opp_id}/reopen",
        json={"reopenStage": "PI Issued", "reason": "Mgr should not reopen"},
        headers=sales_mgr_hdrs,
    )
    assert mgr_reopen.status_code == 403

    # CRM Admin can reopen directly to canonical stage "PI Issued"
    adm_reopen = client.post(
        f"/api/v1/crm/opportunities/{opp_id}/reopen",
        json={"reopenStage": "PI Issued", "reason": "Customer requested revised delivery milestone"},
        headers=crm_admin_hdrs,
    )
    assert adm_reopen.status_code == 200, adm_reopen.text
    opp_after = adm_reopen.json()["opportunity"]
    assert opp_after["status"] == "Open"
    assert opp_after["stage"] == "PI Issued"


def test_seven_role_crm_rbac_permission_matrix():
    """Empirically verify all 7 approved CRM roles across Account, Quotation, PI Print, Settings, and Audit Logs."""
    _ensure_role_and_module_metadata()
    seed = _seed_catalogue_and_tax()
    _, opp_id = _create_account_and_opportunity()

    role_users = {
        "CRM_ADMIN": _provision_user("rbac7_crm_admin", global_roles=["EMPLOYEE"], module_roles=[("CRM", "CRM_ADMIN")])[0],
        "IT_ADMIN": _provision_user("rbac7_it_admin", global_roles=["IT_ADMIN"], module_roles=[])[0],
        "DIRECTOR": _provision_user("rbac7_director", global_roles=["DIRECTOR"], module_roles=[])[0],
        "CRM_SALES_MANAGER": _provision_user("rbac7_sales_mgr", global_roles=["EMPLOYEE"], module_roles=[("CRM", "CRM_SALES_MANAGER")])[0],
        "CRM_SALES_EXECUTIVE": _provision_user("rbac7_sales_exec", global_roles=["EMPLOYEE"], module_roles=[("CRM", "CRM_SALES_EXECUTIVE")])[0],
        "CRM_SALES_COORDINATOR": _provision_user("rbac7_sales_coord", global_roles=["EMPLOYEE"], module_roles=[("CRM", "CRM_SALES_COORDINATOR")])[0],
        "CRM_FINANCE_MANAGER": _provision_user("rbac7_fin_mgr", global_roles=["EMPLOYEE"], module_roles=[("CRM", "CRM_FINANCE_MANAGER")])[0],
    }

    # Create & activate a quotation once so PI print can be tested across all 7 roles
    draft_res = client.post(
        f"/api/v1/crm/opportunities/{opp_id}/quotations",
        json=_draft_payload(seed, "RBAC Matrix Draft"),
        headers=role_users["CRM_SALES_MANAGER"],
    )
    assert draft_res.status_code == 201, draft_res.text
    q_id = draft_res.json()["quotation"]["id"]
    act_res = client.post(
        f"/api/v1/crm/quotations/{q_id}/activate",
        json={"idempotencyKey": uuid.uuid4().hex, "taxType": "INTRA_STATE", "taxConfigurationId": seed["intra_tax_id"]},
        headers=role_users["CRM_SALES_MANAGER"],
    )
    assert act_res.status_code == 200, act_res.text
    act_body = act_res.json()
    pi_id = (act_body.get("proformaInvoice") or act_body.get("invoice") or {}).get("id") or act_body.get("quotation", {}).get("proformaInvoiceId")
    if not pi_id:
        pis_res = client.get(f"/api/v1/crm/opportunities/{opp_id}/proforma-invoices", headers=role_users["CRM_SALES_MANAGER"])
        pi_id = pis_res.json()["proformaInvoices"][0]["id"]

    # 1. Account Create & Edit: CRM_FINANCE_MANAGER must be 403 (read-only); other 6 roles allowed (200/201)
    created_acc_id = None
    for role_name, hdrs in role_users.items():
        res = client.post(
            "/api/v1/crm/accounts",
            json={"name": f"RBAC7 {role_name} {uuid.uuid4().hex[:6]}"},
            headers=hdrs,
        )
        if role_name == "CRM_FINANCE_MANAGER":
            assert res.status_code == 403, f"{role_name} should be blocked from Account create: {res.status_code}"
        else:
            assert res.status_code in (200, 201), f"{role_name} should be allowed Account create: {res.status_code} {res.text}"
            if created_acc_id is None:
                created_acc_id = res.json()["account"]["id"]

    for role_name, hdrs in role_users.items():
        upd_res = client.put(
            f"/api/v1/crm/accounts/{created_acc_id}",
            json={"website": "https://revy.example.com"},
            headers=hdrs,
        )
        if role_name == "CRM_FINANCE_MANAGER":
            assert upd_res.status_code == 403, f"{role_name} should be blocked from Account edit"
        else:
            assert upd_res.status_code == 200, f"{role_name} should be allowed Account edit: {upd_res.status_code}"

    # 2. Draft Quotation Create, Edit & Version Clone: CRM_FINANCE_MANAGER 403; other 6 roles allowed
    sample_draft_id = None
    for role_name, hdrs in role_users.items():
        res = client.post(
            f"/api/v1/crm/opportunities/{opp_id}/quotations",
            json=_draft_payload(seed, f"RBAC7 {role_name}"),
            headers=hdrs,
        )
        if role_name == "CRM_FINANCE_MANAGER":
            assert res.status_code == 403, f"{role_name} should be blocked from Draft Quotation create"
        else:
            assert res.status_code == 201, f"{role_name} should be allowed Draft Quotation create: {res.status_code} {res.text}"
            q_draft_id = res.json()["quotation"]["id"]
            if sample_draft_id is None:
                sample_draft_id = q_draft_id
            edit_res = client.put(
                f"/api/v1/crm/quotations/{q_draft_id}",
                json=_draft_payload(seed, f"RBAC7 Edited {role_name}"),
                headers=hdrs,
            )
            assert edit_res.status_code == 200, f"{role_name} should edit Draft quotation: {edit_res.status_code}"
            ver_res = client.post(f"/api/v1/crm/quotations/{q_draft_id}/versions", headers=hdrs)
            assert ver_res.status_code in (200, 201), f"{role_name} should clone Draft version: {ver_res.status_code}"

    assert client.put(
        f"/api/v1/crm/quotations/{sample_draft_id}",
        json=_draft_payload(seed, "Finance Blocked"),
        headers=role_users["CRM_FINANCE_MANAGER"],
    ).status_code == 403
    assert client.post(
        f"/api/v1/crm/quotations/{sample_draft_id}/versions",
        headers=role_users["CRM_FINANCE_MANAGER"],
    ).status_code == 403

    # 3. Authenticated PI Print (/html): all 7 CRM roles allowed (200); unauthenticated rejected (401)
    unauth_pi = client.get(f"/api/v1/crm/proforma-invoices/{pi_id}/html")
    assert unauth_pi.status_code == 401
    for role_name, hdrs in role_users.items():
        res = client.get(f"/api/v1/crm/proforma-invoices/{pi_id}/html", headers=hdrs)
        assert res.status_code == 200, f"{role_name} should be able to view/print PI: {res.status_code}"

    # 4. CRM Audit Logs & Export (DEC-07): strictly CRM_ADMIN-only
    for role_name, hdrs in role_users.items():
        res_logs = client.get("/api/v1/crm/audit-logs", headers=hdrs)
        res_exp = client.get("/api/v1/crm/audit-logs/export", headers=hdrs)
        if role_name == "CRM_ADMIN":
            assert res_logs.status_code == 200, f"CRM_ADMIN must access CRM audit logs: {res_logs.status_code}"
            assert res_exp.status_code == 200, f"CRM_ADMIN must export CRM audit logs: {res_exp.status_code}"
        else:
            assert res_logs.status_code == 403, f"{role_name} must be 403 on CRM audit logs, got {res_logs.status_code}"
            assert res_exp.status_code == 403, f"{role_name} must be 403 on CRM audit export, got {res_exp.status_code}"

    # 5. Audit Separation (DEC-07): CRM_ADMIN-only user must NOT access Breakfast audit logs
    bms_audit_res = client.get("/api/v1/audit-logs", headers=role_users["CRM_ADMIN"])
    assert bms_audit_res.status_code == 403

