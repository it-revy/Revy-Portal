from datetime import datetime, timedelta, timezone
import pytest
from app.core.database import SessionLocal
from app.breakfast.date_utils import get_kolkata_date_string
from app.users.model import User
from app.mis.model import MisRecord, MisHistory, MisAbsence
from app.core.init_roles import ensure_roles_and_permissions
from app.core.init_modules import ensure_modules_and_memberships


def _login(client, username, password):
    res = client.post("/api/v1/auth/login", json={"username": username, "password": password})
    assert res.status_code == 200, f"Login failed for {username}: {res.text}"
    return {"Authorization": f"Bearer {res.json()['token']}"}


def _assign_mis_member(client, director_headers, username, dept_code, role_code):
    db = SessionLocal()
    try:
        u = db.query(User).filter(User.username == username).first()
        assert u is not None, f"User {username} not found"
        uid = u.id
    finally:
        db.close()

    res = client.post(
        "/api/v1/mis/team/assign",
        headers=director_headers,
        json={"userId": uid, "departmentCode": dept_code, "roleCode": role_code},
    )
    assert res.status_code == 200, f"Failed assigning {username}: {res.text}"
    return uid


def test_complete_mis_workflow_and_strict_permissions(client):
    ensure_roles_and_permissions()
    ensure_modules_and_memberships()

    # Clean up prior MIS test records for idempotency
    db = SessionLocal()
    try:
        db.query(MisHistory).delete()
        db.query(MisAbsence).delete()
        db.query(MisRecord).delete()
        db.commit()
    finally:
        db.close()

    # Log in as Director (rajneesh), IT Admin (vasudev), Lab Emp (jyoti), Lab Admin (nisha), IT Emp (hritika), Admin Admin (faiz), Admin Emp (shahil)
    director_hdrs = _login(client, "rajneesh", "Rajneesh123")
    it_admin_hdrs = _login(client, "vasudev", "Vasudev123")
    jyoti_hdrs = _login(client, "jyoti", "Jyoti123")
    nisha_hdrs = _login(client, "nisha", "Nisha123")
    hritika_hdrs = _login(client, "hritika", "Hritika123")
    faiz_hdrs = _login(client, "faiz", "Faiz123")
    shahil_hdrs = _login(client, "shahil", "Shahil123")

    # Configure MIS Department Assignments (Only Lab, IT, Admin)
    jyoti_id = _assign_mis_member(client, director_hdrs, "jyoti", "LAB", "MIS_EMPLOYEE")
    nisha_id = _assign_mis_member(client, director_hdrs, "nisha", "LAB", "MIS_DEPT_ADMIN")
    hritika_id = _assign_mis_member(client, director_hdrs, "hritika", "IT", "MIS_EMPLOYEE")
    faiz_id = _assign_mis_member(client, director_hdrs, "faiz", "ADMIN", "MIS_DEPT_ADMIN")
    shahil_id = _assign_mis_member(client, director_hdrs, "shahil", "ADMIN", "MIS_EMPLOYEE")
    vasudev_id = _assign_mis_member(client, director_hdrs, "vasudev", "IT", "MIS_DEPT_ADMIN")

    today = get_kolkata_date_string()
    yesterday_dt = datetime.strptime(today, "%Y-%m-%d") - timedelta(days=1)
    yesterday = yesterday_dt.strftime("%Y-%m-%d")
    tomorrow_dt = datetime.strptime(today, "%Y-%m-%d") + timedelta(days=1)
    tomorrow = tomorrow_dt.strftime("%Y-%m-%d")

    # 1. Verify employee cannot create/submit MIS for future date OR past date directly
    future_res = client.post(
        "/api/v1/mis/records",
        headers=jyoti_hdrs,
        json={
            "misDate": tomorrow,
            "activities": [{"plannedActivity": "Future task", "activityStatus": "Pending", "remarks": ""}],
            "submit": True,
        },
    )
    assert future_res.status_code in (400, 422), f"Should block future-date creation: {future_res.text}"

    past_res = client.post(
        "/api/v1/mis/records",
        headers=jyoti_hdrs,
        json={
            "misDate": yesterday,
            "activities": [{"plannedActivity": "Backdated task", "activityStatus": "Pending", "remarks": ""}],
            "submit": True,
        },
    )
    assert past_res.status_code in (400, 422), f"Should block past-date direct creation: {past_res.text}"

    # 2. Employee (Jyoti - Lab) creates & submits today's MIS
    create_res = client.post(
        "/api/v1/mis/records",
        headers=jyoti_hdrs,
        json={
            "misDate": today,
            "activities": [
                {"plannedActivity": "Perform Ammonical nitrogen (4 sample) of BMP", "activityStatus": "Pending", "remarks": "Morning setup"},
                {"plannedActivity": "Perform ALK (4 sample) of BMP", "activityStatus": "In Progress", "remarks": "Titration ongoing"},
            ],
            "submit": True,
        },
    )
    assert create_res.status_code == 200, create_res.text
    jyoti_rec = create_res.json()["record"]
    assert jyoti_rec["workflowStatus"] == "Submitted"
    assert jyoti_rec["canEditActivities"] is False  # Planned activities locked on submit
    assert jyoti_rec["canEditStatusRemarks"] is True  # Same-day Status & Remarks remain open until submitted or 12 AM IST
    jyoti_rec_id = jyoti_rec["id"]
    act1_id = jyoti_rec["activities"][0]["id"]
    act2_id = jyoti_rec["activities"][1]["id"]

    # 3. Employee CANNOT edit planned activities after submit
    bad_edit = client.put(
        f"/api/v1/mis/records/{jyoti_rec_id}/activities",
        headers=jyoti_hdrs,
        json={"activities": [{"id": act1_id, "plannedActivity": "Tampered task", "activityStatus": "Complete"}]},
    )
    assert bad_edit.status_code == 403

    # 4. Employee CAN submit Status & Remarks once same-day (remarks optional), after which it locks!
    sr_submit = client.put(
        f"/api/v1/mis/records/{jyoti_rec_id}/status-remarks",
        headers=jyoti_hdrs,
        json={"items": [{"activityId": act1_id, "activityStatus": "Complete", "remarks": ""}], "submit": True},
    )
    assert sr_submit.status_code == 200, sr_submit.text
    assert sr_submit.json()["record"]["canEditStatusRemarks"] is False

    bad_sr = client.put(
        f"/api/v1/mis/records/{jyoti_rec_id}/status-remarks",
        headers=jyoti_hdrs,
        json={"items": [{"activityId": act1_id, "activityStatus": "Pending", "remarks": "Changed after lock"}]},
    )
    assert bad_sr.status_code == 403, f"Status & Remarks must NOT change after submit without reopen: {bad_sr.text}"

    # 5. Another employee (Shahil - Admin) CAN view Jyoti's MIS (200), but CANNOT reopen it (403)
    unauth_view = client.get(f"/api/v1/mis/records/{jyoti_rec_id}", headers=shahil_hdrs)
    assert unauth_view.status_code == 200
    assert unauth_view.json()["record"]["canReopen"] is False
    shahil_reopen = client.post(
        f"/api/v1/mis/records/{jyoti_rec_id}/reopen",
        headers=shahil_hdrs,
        json={"reopenScope": "ACTIVITY", "reason": "Unauthorized"},
    )
    assert shahil_reopen.status_code == 403

    # 6. Admin Dept Admin (Faiz) CAN view Lab employee (Jyoti) MIS, but CANNOT reopen another department's MIS (403)
    cross_dept = client.get("/api/v1/mis/review/records?department=LAB", headers=faiz_hdrs)
    assert cross_dept.status_code == 200
    faiz_single = client.get(f"/api/v1/mis/records/{jyoti_rec_id}", headers=faiz_hdrs)
    assert faiz_single.status_code == 200
    assert faiz_single.json()["record"]["canReopen"] is False
    faiz_reopen = client.post(
        f"/api/v1/mis/records/{jyoti_rec_id}/reopen",
        headers=faiz_hdrs,
        json={"reopenScope": "ACTIVITY", "reason": "Cross dept reopen"},
    )
    assert faiz_reopen.status_code == 403

    # 7. Lab Admin (Nisha) CAN view Lab employee (Jyoti) MIS, CANNOT edit or submit it, CAN reopen it
    lab_list = client.get("/api/v1/mis/review/records", headers=nisha_hdrs)
    assert lab_list.status_code == 200
    assert any(r["id"] == jyoti_rec_id for r in lab_list.json()["records"])

    # Senior CANNOT edit another user's activities OR status/remarks
    nisha_edit_act = client.put(
        f"/api/v1/mis/records/{jyoti_rec_id}/activities",
        headers=nisha_hdrs,
        json={"activities": [{"id": act1_id, "plannedActivity": "Senior overwrite"}]},
    )
    assert nisha_edit_act.status_code == 403

    nisha_edit_sr = client.put(
        f"/api/v1/mis/records/{jyoti_rec_id}/status-remarks",
        headers=nisha_hdrs,
        json={"items": [{"activityId": act1_id, "activityStatus": "Pending", "remarks": "Senior overwrite"}]},
    )
    assert nisha_edit_sr.status_code == 403

    # 8. Lab Admin (Nisha) reopens Jyoti's MIS with choice ACTIVITY
    reopen_act = client.post(
        f"/api/v1/mis/records/{jyoti_rec_id}/reopen",
        headers=nisha_hdrs,
        json={"reopenScope": "ACTIVITY", "reason": "Fix typo in activity 2"},
    )
    assert reopen_act.status_code == 200, reopen_act.text
    assert reopen_act.json()["record"]["workflowStatus"] == "Reopened for Correction"
    assert reopen_act.json()["record"]["reopenScope"] == "ACTIVITY"

    # Jyoti edits her planned activity and resubmits -> resubmittedAt saved & locked again!
    edit_act = client.put(
        f"/api/v1/mis/records/{jyoti_rec_id}/activities",
        headers=jyoti_hdrs,
        json={
            "activities": [
                {"id": act1_id, "plannedActivity": "Perform Ammonical nitrogen (4 sample) of BMP", "activityStatus": "Complete", "remarks": "4 samples completed"},
                {"id": act2_id, "plannedActivity": "Perform ALK & TS (4 sample) of BMP", "activityStatus": "In Progress", "remarks": "Titration ongoing"},
            ]
        },
    )
    assert edit_act.status_code == 200, edit_act.text

    resubmit_res = client.post(f"/api/v1/mis/records/{jyoti_rec_id}/submit", headers=jyoti_hdrs)
    assert resubmit_res.status_code == 200, resubmit_res.text
    assert resubmit_res.json()["record"]["workflowStatus"] == "Resubmitted"
    assert resubmit_res.json()["record"]["resubmittedAt"] is not None
    assert resubmit_res.json()["record"]["canEditActivities"] is False

    # 9. Lab Admin (Nisha) fills her OWN MIS and submits; Admin Dept Admin (Faiz) CANNOT see Nisha's MIS!
    nisha_own = client.post(
        "/api/v1/mis/records",
        headers=nisha_hdrs,
        json={
            "misDate": today,
            "activities": [{"plannedActivity": "Review COD titration & RSW scale-up", "activityStatus": "Pending", "remarks": ""}],
            "submit": True,
        },
    )
    assert nisha_own.status_code == 200
    nisha_rec_id = nisha_own.json()["record"]["id"]

    # IT Employee Hritika creates MIS
    hritika_own = client.post(
        "/api/v1/mis/records",
        headers=hritika_hdrs,
        json={
            "misDate": today,
            "activities": [{"plannedActivity": "Portal automation scripts", "activityStatus": "In Progress", "remarks": "On track"}],
            "submit": True,
        },
    )
    assert hritika_own.status_code == 200

    # 10. Simulate 12:00 AM midnight date rollover on a past record (yesterday):
    # Insert a Submitted record for yesterday (missed status/remarks update before midnight!)
    db = SessionLocal()
    try:
        yest_rec = MisRecord(
            mis_code=f"MIS-{yesterday.replace('-', '')}-9001",
            user_id=jyoti_id,
            department_id=db.query(MisRecord).filter(MisRecord.id == jyoti_rec_id).first().department_id,
            mis_date=yesterday,
            workflow_status="Submitted",
            submitted_at=datetime.now(timezone.utc) - timedelta(days=1),
        )
        from app.mis.model import MisActivity
        db.add(yest_rec)
        db.flush()
        y_act = MisActivity(
            mis_record_id=yest_rec.id,
            sort_order=1,
            planned_activity="Yesterday TS sample prep",
            activity_status="Pending",
            remarks=None,
        )
        db.add(y_act)
        db.commit()
        yest_rec_id = yest_rec.id
        y_act_id = y_act.id
    finally:
        db.close()

    # Employee tries updating yesterday's Status/Remarks after 12 AM -> MUST BE BLOCKED (403)!
    yest_fail = client.put(
        f"/api/v1/mis/records/{yest_rec_id}/status-remarks",
        headers=jyoti_hdrs,
        json={"items": [{"activityId": y_act_id, "activityStatus": "Complete", "remarks": "Forgot yesterday"}]},
    )
    assert yest_fail.status_code == 403, f"Past date status/remarks must lock at 12 AM: {yest_fail.text}"

    # Senior (Nisha) reopens yesterday's MIS with choice STATUS_REMARKS -> Activities stay locked, Status/Remarks open for Jyoti!
    yest_reopen = client.post(
        f"/api/v1/mis/records/{yest_rec_id}/reopen",
        headers=nisha_hdrs,
        json={"reopenScope": "STATUS_REMARKS", "reason": "Missed yesterday status update"},
    )
    assert yest_reopen.status_code == 200
    assert yest_reopen.json()["record"]["isOwner"] is False
    assert yest_reopen.json()["record"]["canEditStatusRemarks"] is False  # Senior cannot edit!

    # Now Jyoti fetches her own reopened past-date MIS
    jyoti_yest_view = client.get(f"/api/v1/mis/records/{yest_rec_id}", headers=jyoti_hdrs)
    assert jyoti_yest_view.status_code == 200
    assert jyoti_yest_view.json()["record"]["isOwner"] is True
    assert jyoti_yest_view.json()["record"]["canEditActivities"] is False
    assert jyoti_yest_view.json()["record"]["canEditStatusRemarks"] is True

    # Try editing activity while reopened for STATUS_REMARKS -> Blocked!
    yest_act_fail = client.put(
        f"/api/v1/mis/records/{yest_rec_id}/activities",
        headers=jyoti_hdrs,
        json={"activities": [{"id": y_act_id, "plannedActivity": "Changed text", "activityStatus": "Complete"}]},
    )
    assert yest_act_fail.status_code == 403

    # Update Status/Remarks & Resubmit -> Locks again immediately (both Activities & Status/Remarks)!
    yest_sr_ok = client.put(
        f"/api/v1/mis/records/{yest_rec_id}/status-remarks",
        headers=jyoti_hdrs,
        json={"items": [{"activityId": y_act_id, "activityStatus": "Complete", "remarks": "Done yesterday evening"}], "submit": False},
    )
    assert yest_sr_ok.status_code == 200
    yest_resubmit = client.post(f"/api/v1/mis/records/{yest_rec_id}/submit", headers=jyoti_hdrs)
    assert yest_resubmit.status_code == 200
    assert yest_resubmit.json()["record"]["workflowStatus"] == "Resubmitted"
    assert yest_resubmit.json()["record"]["canEditActivities"] is False
    assert yest_resubmit.json()["record"]["canEditStatusRemarks"] is False  # Locked immediately again!

    # 11. IT Admin (Vasudev) submits his own MIS
    vasudev_own = client.post(
        "/api/v1/mis/records",
        headers=it_admin_hdrs,
        json={
            "misDate": today,
            "activities": [{"plannedActivity": "CRM UI & Handover doc", "activityStatus": "Pending", "remarks": ""}],
            "submit": True,
        },
    )
    assert vasudev_own.status_code == 200
    vasudev_rec_id = vasudev_own.json()["record"]["id"]

    # CRITICAL RULE: IT Admin CANNOT reopen his OWN MIS! Only Director can!
    it_self_reopen = client.post(
        f"/api/v1/mis/records/{vasudev_rec_id}/reopen",
        headers=it_admin_hdrs,
        json={"reopenScope": "ACTIVITY", "reason": "Self reopen attempt"},
    )
    assert it_self_reopen.status_code == 403, f"IT Admin must NOT reopen own MIS: {it_self_reopen.text}"

    # Director CAN reopen IT Admin's MIS (and Lab Admin's MIS)
    dir_reopen_it = client.post(
        f"/api/v1/mis/records/{vasudev_rec_id}/reopen",
        headers=director_hdrs,
        json={"reopenScope": "ACTIVITY", "reason": "Update priority"},
    )
    assert dir_reopen_it.status_code == 200, dir_reopen_it.text
    assert dir_reopen_it.json()["record"]["workflowStatus"] == "Reopened for Correction"

    # Director CANNOT edit IT Admin's MIS directly!
    dir_edit_it = client.put(
        f"/api/v1/mis/records/{vasudev_rec_id}/activities",
        headers=director_hdrs,
        json={"activities": [{"plannedActivity": "Director trying to edit"}]},
    )
    assert dir_edit_it.status_code == 403

    # 12. Audit History access: Employees & Dept Admins get 403; IT Admin & Director get 200!
    assert client.get("/api/v1/mis/history", headers=jyoti_hdrs).status_code == 403
    assert client.get("/api/v1/mis/history", headers=nisha_hdrs).status_code == 403

    dir_hist = client.get("/api/v1/mis/history", headers=director_hdrs)
    assert dir_hist.status_code == 200
    it_hist = client.get("/api/v1/mis/history", headers=it_admin_hdrs)
    assert it_hist.status_code == 200

    hist_rows = dir_hist.json()["history"]
    assert any(h["action"] == "ACTIVITY_UPDATED" and h["previousValue"] == "Perform ALK (4 sample) of BMP" and h["newValue"] == "Perform ALK & TS (4 sample) of BMP" for h in hist_rows)
    assert any(h["action"] == "STATUS_UPDATED" and h["previousValue"] == "Pending" and h["newValue"] == "Complete" for h in hist_rows)
    assert any(h["action"] == "REMARKS_UPDATED" and h["newValue"] == "Done yesterday evening" for h in hist_rows)

    # 13. Test Individual 45-Day Retention (only row > 45 days old gets purged; today's rows stay!)
    db = SessionLocal()
    try:
        old_hist = MisHistory(
            mis_record_id=jyoti_rec_id,
            owner_user_id=jyoti_id,
            changed_by_id=jyoti_id,
            action="STATUS_UPDATED",
            field_name="activity_status",
            previous_value="Pending",
            new_value="Complete",
            details="Expired 46-day-old row",
            created_at=datetime.now(timezone.utc) - timedelta(days=46),
            expires_at=datetime.now(timezone.utc) - timedelta(days=1),
        )
        db.add(old_hist)
        db.commit()
        old_hist_id = old_hist.id
    finally:
        db.close()

    hist_after_purge = client.get("/api/v1/mis/history", headers=director_hdrs)
    assert hist_after_purge.status_code == 200
    returned_ids = {h["id"] for h in hist_after_purge.json()["history"]}
    assert old_hist_id not in returned_ids
    assert len(returned_ids) >= 3  # Recent rows strictly preserved!

    # 14. Director marks an Absence & Consolidated Report returns all 3 departments + absence
    abs_res = client.post(
        "/api/v1/mis/absences",
        headers=director_hdrs,
        json={"userId": shahil_id, "absenceDate": today, "reason": "Medical Leave", "preApproved": True},
    )
    assert abs_res.status_code == 200, abs_res.text
    assert abs_res.json()["absence"]["informedLabel"] == "Yes"

    # Employee cannot mark absence
    emp_abs_fail = client.post(
        "/api/v1/mis/absences",
        headers=jyoti_hdrs,
        json={"userId": shahil_id, "absenceDate": today, "reason": "Unauthorized", "preApproved": False},
    )
    assert emp_abs_fail.status_code == 403

    report_res = client.get(f"/api/v1/mis/consolidated?misDate={today}", headers=it_admin_hdrs)
    assert report_res.status_code == 200
    rep = report_res.json()["report"]
    dept_codes = [d["departmentCode"] for d in rep["departments"]]
    assert dept_codes == ["LAB", "IT", "ADMIN"]
    assert len(rep["absences"]) >= 1


def test_mis_validations_draft_and_missed_date_unlock(client):
    ensure_roles_and_permissions()
    ensure_modules_and_memberships()

    db = SessionLocal()
    try:
        db.query(MisHistory).delete()
        db.query(MisAbsence).delete()
        db.query(MisRecord).delete()
        db.commit()
    finally:
        db.close()

    director_hdrs = _login(client, "rajneesh", "Rajneesh123")
    shahil_hdrs = _login(client, "shahil", "Shahil123")
    faiz_hdrs = _login(client, "faiz", "Faiz123")

    shahil_id = _assign_mis_member(client, director_hdrs, "shahil", "ADMIN", "MIS_EMPLOYEE")
    _assign_mis_member(client, director_hdrs, "faiz", "ADMIN", "MIS_DEPT_ADMIN")

    today = get_kolkata_date_string()
    two_days_ago = (datetime.strptime(today, "%Y-%m-%d") - timedelta(days=2)).strftime("%Y-%m-%d")
    tomorrow = (datetime.strptime(today, "%Y-%m-%d") + timedelta(days=1)).strftime("%Y-%m-%d")

    # 1. Input validations: empty activities, invalid status, invalid department, invalid reopen scope
    assert client.post("/api/v1/mis/records", headers=shahil_hdrs, json={"misDate": today, "activities": [], "submit": False}).status_code == 400
    assert client.post(
        "/api/v1/mis/records",
        headers=shahil_hdrs,
        json={"misDate": today, "activities": [{"plannedActivity": "Task 1", "activityStatus": "INVALID"}], "submit": False},
    ).status_code == 400
    assert client.post(
        "/api/v1/mis/team/assign",
        headers=director_hdrs,
        json={"userId": shahil_id, "departmentCode": "HR", "roleCode": "MIS_EMPLOYEE"},
    ).status_code == 400

    # 2. Draft save -> edit draft -> submit -> locked
    draft_res = client.post(
        "/api/v1/mis/records",
        headers=shahil_hdrs,
        json={
            "misDate": today,
            "activities": [{"plannedActivity": "Draft task 1", "activityStatus": "Pending", "remarks": "Initial"}],
            "submit": False,
        },
    )
    assert draft_res.status_code == 200
    draft_rec = draft_res.json()["record"]
    assert draft_rec["workflowStatus"] == "Draft"
    assert draft_rec["canEditActivities"] is True
    assert draft_rec["canEditStatusRemarks"] is True
    assert draft_rec["canSubmit"] is True

    # Senior cannot reopen a Draft
    assert client.post(
        f"/api/v1/mis/records/{draft_rec['id']}/reopen",
        headers=faiz_hdrs,
        json={"reopenScope": "ACTIVITY", "reason": "Test"},
    ).status_code == 403

    # Owner submits Draft
    sub_res = client.post(f"/api/v1/mis/records/{draft_rec['id']}/submit", headers=shahil_hdrs)
    assert sub_res.status_code == 200
    assert sub_res.json()["record"]["workflowStatus"] == "Submitted"
    assert sub_res.json()["record"]["canEditActivities"] is False
    assert sub_res.json()["record"]["canEditStatusRemarks"] is True

    # 3. Missed past date unlock: cannot unlock future date, cannot self-unlock, senior CAN unlock past missed date
    assert client.post(
        "/api/v1/mis/records/unlock-missed-date",
        headers=faiz_hdrs,
        json={"userId": shahil_id, "misDate": tomorrow, "reopenScope": "ACTIVITY"},
    ).status_code == 400

    assert client.post(
        "/api/v1/mis/records/unlock-missed-date",
        headers=shahil_hdrs,
        json={"userId": shahil_id, "misDate": two_days_ago, "reopenScope": "ACTIVITY"},
    ).status_code == 403

    unlock_res = client.post(
        "/api/v1/mis/records/unlock-missed-date",
        headers=faiz_hdrs,
        json={"userId": shahil_id, "misDate": two_days_ago, "reopenScope": "ACTIVITY", "reason": "Missed entry"},
    )
    assert unlock_res.status_code == 200, unlock_res.text
    missed_rec_id = unlock_res.json()["record"]["id"]

    # Shahil fills and submits the unlocked past date -> Resubmitted & locked!
    fill_missed = client.put(
        f"/api/v1/mis/records/{missed_rec_id}/activities",
        headers=shahil_hdrs,
        json={"activities": [{"plannedActivity": "Admin register audit", "activityStatus": "Complete", "remarks": "Completed"}]},
    )
    assert fill_missed.status_code == 200, fill_missed.text
    resub_missed = client.post(f"/api/v1/mis/records/{missed_rec_id}/submit", headers=shahil_hdrs)
    assert resub_missed.status_code == 200
    assert resub_missed.json()["record"]["workflowStatus"] == "Resubmitted"
    assert resub_missed.json()["record"]["canEditActivities"] is False
    assert resub_missed.json()["record"]["canEditStatusRemarks"] is False
