from typing import Optional
from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.dependencies import require_module_access, CurrentUser
from app.mis.service import MisService
from app.mis.schema import (
    MisRecordCreateRequest,
    MisRecordUpdateRequest,
    MisStatusRemarksUpdateRequest,
    MisReopenRequest,
    MisUnlockMissedDateRequest,
    MisUserAssignmentRequest,
    MisAbsenceCreateRequest,
)

router = APIRouter(
    prefix="/mis",
    tags=["MIS - Management Information System"],
    dependencies=[Depends(require_module_access("MIS"))]
)


@router.get("/status")
def mis_status(current_user: CurrentUser = Depends(require_module_access("MIS"))):
    return {"success": True, "module": "MIS", "message": "Authorized access to MIS service"}


@router.get("/me/context")
def get_my_mis_context(
    current_user: CurrentUser = Depends(require_module_access("MIS")),
    db: Session = Depends(get_db)
):
    service = MisService(db)
    ctx = service.get_actor_context(current_user)
    depts = service.ensure_mis_departments()
    return {
        "success": True,
        "context": {
            "userId": ctx["userId"],
            "name": ctx["name"],
            "username": ctx["username"],
            "employeeId": ctx["employeeId"],
            "misRoleCode": ctx["misRoleCode"],
            "isDirector": ctx["isDirector"],
            "isItAdmin": ctx["isItAdmin"],
            "isManagerTier": ctx["isManagerTier"],
            "isDeptAdmin": ctx["isDeptAdmin"],
            "isEmployee": ctx["isEmployee"],
            "departmentId": ctx["departmentId"],
            "departmentCode": ctx["departmentCode"],
            "departmentName": ctx["departmentName"],
            "canViewAllDepartments": ctx["canViewAllDepartments"],
            "canViewDepartmentJuniors": ctx["canViewDepartmentJuniors"],
            "canUseReopenOrUnlock": ctx["canUseReopenOrUnlock"],
            "canViewAuditHistory": ctx["canViewAuditHistory"],
            "canMarkAbsence": ctx["canMarkAbsence"],
            "canManageTeam": ctx["canManageTeam"],
            "todayIst": ctx["todayIst"],
            "departments": [
                {"id": d.id, "code": d.code, "name": d.name}
                for d in [depts["LAB"], depts["IT"], depts["ADMIN"]]
            ]
        }
    }


@router.get("/records/my")
def list_my_mis_records(
    fromDate: Optional[str] = Query(None),
    toDate: Optional[str] = Query(None),
    current_user: CurrentUser = Depends(require_module_access("MIS")),
    db: Session = Depends(get_db)
):
    service = MisService(db)
    ctx = service.get_actor_context(current_user)
    records = service.list_my_records(ctx, from_date=fromDate, to_date=toDate)
    return {"success": True, "records": records}


@router.get("/records/my/by-date/{mis_date}")
def get_my_mis_by_date(
    mis_date: str,
    current_user: CurrentUser = Depends(require_module_access("MIS")),
    db: Session = Depends(get_db)
):
    service = MisService(db)
    ctx = service.get_actor_context(current_user)
    rec = service.get_my_record_by_date(ctx, mis_date)
    return {"success": True, "record": rec, "todayIst": ctx["todayIst"]}


@router.post("/records")
def create_or_save_mis_record(
    payload: MisRecordCreateRequest,
    current_user: CurrentUser = Depends(require_module_access("MIS")),
    db: Session = Depends(get_db)
):
    service = MisService(db)
    ctx = service.get_actor_context(current_user)
    rec = service.create_or_save_draft(ctx, payload.model_dump())
    return {
        "success": True,
        "message": "MIS submitted successfully." if payload.submit else "MIS draft saved successfully.",
        "record": rec
    }


@router.get("/records/{record_id}")
def get_mis_record_by_id(
    record_id: str,
    current_user: CurrentUser = Depends(require_module_access("MIS")),
    db: Session = Depends(get_db)
):
    service = MisService(db)
    ctx = service.get_actor_context(current_user)
    rec = service.get_record_by_id(ctx, record_id)
    return {"success": True, "record": rec}


@router.put("/records/{record_id}/activities")
def update_mis_activities(
    record_id: str,
    payload: MisRecordUpdateRequest,
    current_user: CurrentUser = Depends(require_module_access("MIS")),
    db: Session = Depends(get_db)
):
    service = MisService(db)
    ctx = service.get_actor_context(current_user)
    rec = service.update_activities(ctx, record_id, payload.model_dump(), submit_after=False)
    return {"success": True, "message": "Planned activities updated.", "record": rec}


@router.put("/records/{record_id}/status-remarks")
def update_mis_status_and_remarks(
    record_id: str,
    payload: MisStatusRemarksUpdateRequest,
    current_user: CurrentUser = Depends(require_module_access("MIS")),
    db: Session = Depends(get_db)
):
    service = MisService(db)
    ctx = service.get_actor_context(current_user)
    rec = service.update_status_and_remarks(ctx, record_id, payload.model_dump())
    return {"success": True, "message": "Status and remarks updated.", "record": rec}


@router.post("/records/{record_id}/submit")
def submit_or_resubmit_mis_record(
    record_id: str,
    current_user: CurrentUser = Depends(require_module_access("MIS")),
    db: Session = Depends(get_db)
):
    service = MisService(db)
    ctx = service.get_actor_context(current_user)
    rec = service.submit_or_resubmit(ctx, record_id)
    return {"success": True, "message": f"MIS marked as {rec['workflowStatus']}.", "record": rec}


@router.post("/records/{record_id}/reopen")
def reopen_mis_record(
    record_id: str,
    payload: MisReopenRequest,
    current_user: CurrentUser = Depends(require_module_access("MIS")),
    db: Session = Depends(get_db)
):
    service = MisService(db)
    ctx = service.get_actor_context(current_user)
    rec = service.reopen_record(ctx, record_id, reopen_scope=payload.reopenScope, reason=payload.reason)
    return {"success": True, "message": "MIS reopened for owner correction.", "record": rec}


@router.post("/records/unlock-missed-date")
def unlock_missed_past_date(
    payload: MisUnlockMissedDateRequest,
    current_user: CurrentUser = Depends(require_module_access("MIS")),
    db: Session = Depends(get_db)
):
    service = MisService(db)
    ctx = service.get_actor_context(current_user)
    rec = service.unlock_missed_past_date(
        ctx,
        target_user_id=payload.userId,
        mis_date=payload.misDate,
        reopen_scope=payload.reopenScope,
        reason=payload.reason
    )
    return {"success": True, "message": "Past date unlocked/reopened for employee submission.", "record": rec}


@router.get("/review/records")
def list_review_mis_records(
    department: Optional[str] = Query("ALL"),
    userId: Optional[str] = Query("ALL"),
    misDate: Optional[str] = Query(None),
    fromDate: Optional[str] = Query(None),
    toDate: Optional[str] = Query(None),
    workflowStatus: Optional[str] = Query("ALL"),
    scope: Optional[str] = Query("all"),
    current_user: CurrentUser = Depends(require_module_access("MIS")),
    db: Session = Depends(get_db)
):
    service = MisService(db)
    ctx = service.get_actor_context(current_user)
    records = service.list_visible_records(
        ctx,
        department_code=department,
        user_id=userId,
        mis_date=misDate,
        from_date=fromDate,
        to_date=toDate,
        workflow_status=workflowStatus,
        scope=scope
    )
    return {"success": True, "records": records}


@router.get("/consolidated")
def get_consolidated_daily_report(
    misDate: Optional[str] = Query(None),
    department: Optional[str] = Query("ALL"),
    current_user: CurrentUser = Depends(require_module_access("MIS")),
    db: Session = Depends(get_db)
):
    service = MisService(db)
    ctx = service.get_actor_context(current_user)
    target_date = misDate or ctx["todayIst"]
    report = service.get_consolidated_daily_report(ctx, mis_date=target_date, department_code=department)
    return {"success": True, "report": report}


@router.get("/history")
def list_mis_audit_history(
    department: Optional[str] = Query("ALL"),
    userId: Optional[str] = Query("ALL"),
    misDate: Optional[str] = Query(None),
    limit: int = Query(200, ge=1, le=500),
    current_user: CurrentUser = Depends(require_module_access("MIS")),
    db: Session = Depends(get_db)
):
    service = MisService(db)
    ctx = service.get_actor_context(current_user)
    history = service.list_audit_history(
        ctx,
        department_code=department,
        owner_user_id=userId,
        mis_date=misDate,
        limit=limit
    )
    return {"success": True, "history": history, "retentionDays": 45}


@router.post("/absences")
def mark_mis_absence(
    payload: MisAbsenceCreateRequest,
    current_user: CurrentUser = Depends(require_module_access("MIS")),
    db: Session = Depends(get_db)
):
    service = MisService(db)
    ctx = service.get_actor_context(current_user)
    ab = service.mark_absence(ctx, payload.model_dump())
    return {"success": True, "message": "Absence recorded in Daily MIS Report.", "absence": ab}


@router.delete("/absences/{absence_id}")
def delete_mis_absence(
    absence_id: str,
    current_user: CurrentUser = Depends(require_module_access("MIS")),
    db: Session = Depends(get_db)
):
    service = MisService(db)
    ctx = service.get_actor_context(current_user)
    return service.remove_absence(ctx, absence_id)


@router.get("/team")
def list_mis_team(
    department: Optional[str] = Query("ALL"),
    current_user: CurrentUser = Depends(require_module_access("MIS")),
    db: Session = Depends(get_db)
):
    service = MisService(db)
    ctx = service.get_actor_context(current_user)
    members = service.list_team_members(ctx, department_code=department)
    return {"success": True, "members": members}


@router.post("/team/assign")
def assign_mis_team_member(
    payload: MisUserAssignmentRequest,
    current_user: CurrentUser = Depends(require_module_access("MIS")),
    db: Session = Depends(get_db)
):
    service = MisService(db)
    ctx = service.get_actor_context(current_user)
    res = service.assign_user_to_mis_department(ctx, payload.model_dump())
    return res
