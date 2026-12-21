import json
import logging
from datetime import datetime, timedelta, timezone
from typing import List, Dict, Any, Optional, Tuple
from sqlalchemy.orm import Session, joinedload
from sqlalchemy import or_, and_, func

from app.core.dependencies import CurrentUser
from app.core.exceptions import (
    ValidationError,
    NotFoundError,
    PermissionDeniedError,
    ConflictError
)
from app.breakfast.date_utils import (
    get_kolkata_date_string,
    serialize_utc_timestamp
)
from app.users.model import User
from app.employees.model import Department, Employee
from app.modules.model import Module, ModuleRole, UserModuleMembership
from app.mis.model import (
    MisUserProfile,
    MisRecord,
    MisActivity,
    MisHistory,
    MisAbsence,
    MIS_DEPARTMENT_CODES,
    MIS_DEPARTMENT_NAMES,
    MIS_ACTIVITY_STATUSES,
    MIS_REOPEN_SCOPES,
)

logger = logging.getLogger("revy.mis.service")

HISTORY_RETENTION_DAYS = 45


class MisService:
    def __init__(self, db: Session):
        self.db = db

    # =========================================================================
    # 1. DEPARTMENT & HIERARCHY HELPERS
    # =========================================================================

    def ensure_mis_departments(self) -> Dict[str, Department]:
        """Ensures only the 3 authoritative MIS departments (Lab, IT, Admin) exist."""
        specs = [
            ("LAB", "Lab", "Laboratory & Research Operations"),
            ("IT", "IT", "Information Technology & Portal Engineering"),
            ("ADMIN", "Admin", "Administration, Operations & Support"),
        ]
        existing = self.db.query(Department).filter(
            or_(Department.code.in_(MIS_DEPARTMENT_CODES), Department.name.in_(MIS_DEPARTMENT_NAMES))
        ).all()
        by_code = {}
        for d in existing:
            if d.code and d.code.upper() in MIS_DEPARTMENT_CODES:
                by_code[d.code.upper()] = d
            elif d.name.strip().lower() == "lab":
                by_code["LAB"] = d
            elif d.name.strip().lower() == "it":
                by_code["IT"] = d
            elif d.name.strip().lower() == "admin":
                by_code["ADMIN"] = d

        for code, name, desc in specs:
            if code not in by_code:
                d = Department(code=code, name=name, description=desc)
                self.db.add(d)
                self.db.flush()
                by_code[code] = d
            else:
                d = by_code[code]
                if not d.code:
                    d.code = code
                if d.name != name and d.name.strip().lower() == name.lower():
                    d.name = name
        self.db.flush()
        return by_code

    def resolve_mis_department(self, identifier: str) -> Department:
        depts = self.ensure_mis_departments()
        clean = (identifier or "").strip().upper()
        if clean in ("LAB", "LABORATORY"):
            return depts["LAB"]
        if clean == "IT":
            return depts["IT"]
        if clean in ("ADMIN", "ADMINISTRATION"):
            return depts["ADMIN"]
        raise ValidationError(f"Invalid MIS department '{identifier}'. Only Lab, IT, and Admin are supported.")

    def _get_user_global_flags(self, user: User) -> Tuple[bool, bool]:
        codes = {r.code.upper() for r in (user.roles or []) if r.code}
        is_director = "DIRECTOR" in codes or "CEO" in codes
        is_it_admin = "IT_ADMIN" in codes
        return is_director, is_it_admin

    def _get_user_mis_role_code(self, user: User) -> Optional[str]:
        for m in (user.module_memberships or []):
            if m.is_active and m.module and m.module.code == "MIS" and m.role:
                return m.role.code.upper()
        return None

    def get_actor_context(self, current_user: CurrentUser) -> Dict[str, Any]:
        """
        Determines exact MIS authorization tier for current_user:
        - Director (DIRECTOR): full portal + can reopen anyone (including IT_ADMIN), marks absences, views 45-day audit history.
        - IT Admin (IT_ADMIN): sees Manager dashboard, all 3 depts, 45-day audit history, can reopen employees/Dept Admins (NOT self, NOT IT_ADMIN).
        - Manager (MIS_MANAGER / MIS_ADMIN): sees Manager dashboard, all 3 depts, 45-day audit history, can reopen employees & Dept Admins (NOT self, NOT IT_ADMIN).
        - Dept Admin (MIS_DEPT_ADMIN): sees own MIS + junior MIS_EMPLOYEE records in own dept ONLY; can reopen junior MIS_EMPLOYEE in own dept ONLY; NO audit history.
        - Employee (MIS_EMPLOYEE): sees/edits/submits own MIS ONLY; NO audit history.
        """
        user = current_user.user
        is_director, is_it_admin = self._get_user_global_flags(user)
        mis_mod_role = self._get_user_mis_role_code(user)

        profile = self.db.query(MisUserProfile).filter(
            MisUserProfile.user_id == user.id,
            MisUserProfile.is_active == True
        ).first()

        # If IT_ADMIN or Director doesn't have an explicit MisUserProfile yet and fills own MIS, map IT for IT_ADMIN / Admin for Director
        dept = profile.department if profile else None
        if not dept and (is_it_admin or is_director):
            depts = self.ensure_mis_departments()
            dept = depts["IT"] if is_it_admin else depts["ADMIN"]

        is_manager_tier = bool(
            is_director
            or is_it_admin
            or mis_mod_role in ("MIS_MANAGER", "MIS_ADMIN")
        )
        is_dept_admin = bool(not is_manager_tier and mis_mod_role == "MIS_DEPT_ADMIN")
        is_employee = bool(not is_manager_tier and not is_dept_admin)

        can_view_all_depts = True  # Everyone can view All Department MIS (read-only for other depts / employees)
        can_view_dept_juniors = is_dept_admin
        can_use_reopen_or_unlock = bool(is_manager_tier or is_dept_admin)
        can_view_audit_history = is_manager_tier  # Strictly Manager / Director / IT Admin
        can_mark_absence = bool(is_director or mis_mod_role in ("MIS_MANAGER", "MIS_ADMIN"))
        can_manage_team = is_manager_tier

        return {
            "user": user,
            "userId": user.id,
            "name": user.name or user.username,
            "username": user.username,
            "employeeId": user.employee.employee_id if user.employee else None,
            "isDirector": is_director,
            "isItAdmin": is_it_admin,
            "misRoleCode": mis_mod_role or ("DIRECTOR" if is_director else "IT_ADMIN" if is_it_admin else "MIS_EMPLOYEE"),
            "isManagerTier": is_manager_tier,
            "isDeptAdmin": is_dept_admin,
            "isEmployee": is_employee,
            "departmentId": dept.id if dept else None,
            "departmentCode": dept.code if dept else None,
            "departmentName": dept.name if dept else None,
            "canViewAllDepartments": can_view_all_depts,
            "canViewDepartmentJuniors": can_view_dept_juniors,
            "canUseReopenOrUnlock": can_use_reopen_or_unlock,
            "canViewAuditHistory": can_view_audit_history,
            "canMarkAbsence": can_mark_absence,
            "canManageTeam": can_manage_team,
            "todayIst": get_kolkata_date_string(),
        }

    def _can_actor_reopen_record(self, actor_ctx: Dict[str, Any], target_record: MisRecord) -> Tuple[bool, str]:
        """
        Enforces strict reopening hierarchy:
        1. Nobody can EVER reopen their own MIS (even IT Admin, Dept Admin, or Manager).
        2. Only DIRECTOR can reopen an IT_ADMIN's MIS.
        3. Only DIRECTOR, IT_ADMIN, or MIS_MANAGER/MIS_ADMIN can reopen a MIS_DEPT_ADMIN or MIS_MANAGER MIS.
        4. MIS_DEPT_ADMIN can ONLY reopen MIS_EMPLOYEE records within their OWN MIS department.
        """
        if str(target_record.user_id) == str(actor_ctx["userId"]):
            if actor_ctx["isItAdmin"] and not actor_ctx["isDirector"]:
                return False, "IT Admin cannot reopen their own MIS. Only the Director can reopen IT Admin's MIS."
            return False, "You cannot reopen your own MIS. Only your senior or Director can reopen it."

        if target_record.workflow_status == "Draft":
            return False, "Draft MIS records do not need reopening; the owner can edit directly."

        if target_record.workflow_status == "Cancelled - On Leave":
            return False, "MIS cancelled due to leave cannot be reopened."

        target_owner = target_record.owner or self.db.query(User).filter(User.id == target_record.user_id).first()
        if not target_owner:
            return False, "Target MIS owner not found."

        target_is_director, target_is_it_admin = self._get_user_global_flags(target_owner)
        target_mis_role = self._get_user_mis_role_code(target_owner) or "MIS_EMPLOYEE"

        # If target owner is IT_ADMIN (and actor is not Director): STRICTLY BLOCKED
        if target_is_it_admin and not actor_ctx["isDirector"]:
            return False, "Only the Director can reopen an IT Admin's MIS."

        if target_is_director and not actor_ctx["isDirector"]:
            return False, "Director MIS records cannot be reopened by subordinates."

        if actor_ctx["isDirector"]:
            return True, ""

        if actor_ctx["isManagerTier"]:
            # IT_ADMIN or MIS_MANAGER can reopen MIS_EMPLOYEE and MIS_DEPT_ADMIN
            if target_mis_role in ("MIS_MANAGER", "MIS_ADMIN") and not actor_ctx["isDirector"]:
                return False, "Only the Director can reopen an MIS Admin's MIS."
            return True, ""

        if actor_ctx["isDeptAdmin"]:
            # Dept Admin can ONLY reopen MIS_EMPLOYEE in their OWN department
            if not actor_ctx["departmentId"] or str(target_record.department_id) != str(actor_ctx["departmentId"]):
                return False, "Department Admins can only reopen MIS records within their own department."
            if target_mis_role != "MIS_EMPLOYEE":
                return False, "Department Admins can only reopen regular employees' MIS, not another Department Admin or MIS Admin."
            return True, ""

        return False, "Employees do not have permission to reopen MIS records."

    def _can_actor_view_record(self, actor_ctx: Dict[str, Any], target_record: MisRecord) -> bool:
        # All MIS users can view all departments' MIS records (read-only unless owner; reopen restricted by _can_actor_reopen_record)
        return True

    # =========================================================================
    # 2. LOCKING & PERMISSION FLAGS PER RECORD
    # =========================================================================

    def compute_record_flags(self, record: MisRecord, viewer_user_id: str, today_ist: Optional[str] = None) -> Dict[str, Any]:
        today = today_ist or get_kolkata_date_string()
        is_owner = str(record.user_id) == str(viewer_user_id)
        is_today = record.mis_date == today
        is_past = record.mis_date < today
        is_future = record.mis_date > today

        can_edit_activities = False
        can_edit_status_remarks = False
        can_submit = False
        can_resubmit = False
        lock_reason = None

        if not is_owner:
            lock_reason = "Read-only: Only the MIS owner can edit or submit this record."
        elif is_future:
            lock_reason = "Future-date MIS entries are not allowed. Only today's MIS can be created or submitted."
        elif record.workflow_status == "Cancelled - On Leave":
            lock_reason = "Cancelled due to approved leave/absence."
        elif record.workflow_status == "Draft":
            if is_past:
                lock_reason = "Past-date Draft locked at 12:00 AM IST. Ask your department administrator to reopen."
            else:
                can_edit_activities = True
                can_edit_status_remarks = True
                can_submit = True
        elif record.workflow_status == "Submitted":
            can_edit_activities = False
            if is_today and record.status_remarks_submitted_at is None:
                can_edit_status_remarks = True
                lock_reason = "Planned activities locked after submission. Status & Remarks remain open today until you click Submit Status & Remarks or until 12:00 AM IST."
            else:
                can_edit_status_remarks = False
                lock_reason = "MIS is submitted and locked. Ask your department administrator to reopen if Status, Remarks, or Planned Activities need updates."
        elif record.workflow_status == "Resubmitted":
            can_edit_activities = False
            can_edit_status_remarks = False
            lock_reason = "MIS is resubmitted and locked. Ask your department administrator to reopen if further changes are needed."
        elif record.workflow_status == "Reopened for Correction":
            scope = (record.reopen_scope or "ACTIVITY").upper()
            if scope == "ACTIVITY":
                can_edit_activities = True
                can_edit_status_remarks = False
                lock_reason = f"Reopened for Planned Activity correction by {record.reopened_by.name if record.reopened_by else 'Department Administrator'}. Status & Remarks remain locked."
            elif scope == "STATUS_REMARKS":
                can_edit_activities = False
                can_edit_status_remarks = True
                lock_reason = f"Reopened for Status & Remarks correction by {record.reopened_by.name if record.reopened_by else 'Department Administrator'}. Planned activities remain locked."
            can_resubmit = True

        return {
            "isOwner": is_owner,
            "isToday": is_today,
            "isPastDate": is_past,
            "isFutureDate": is_future,
            "canEditActivities": can_edit_activities,
            "canEditStatusRemarks": can_edit_status_remarks,
            "canSubmit": can_submit,
            "canResubmit": can_resubmit,
            "lockReason": lock_reason,
        }

    def serialize_record(self, record: MisRecord, actor_ctx: Dict[str, Any]) -> Dict[str, Any]:
        flags = self.compute_record_flags(record, actor_ctx["userId"], actor_ctx["todayIst"])
        can_reopen, _ = self._can_actor_reopen_record(actor_ctx, record)

        owner = record.owner
        emp = owner.employee if owner else None
        dept = record.department
        owner_mis_role = self._get_user_mis_role_code(owner) if owner else None

        activities_data = [
            {
                "id": act.id,
                "misRecordId": act.mis_record_id,
                "sortOrder": act.sort_order,
                "plannedActivity": act.planned_activity,
                "activityStatus": act.activity_status,
                "remarks": act.remarks or "",
                "createdAt": serialize_utc_timestamp(act.created_at),
                "updatedAt": serialize_utc_timestamp(act.updated_at),
            }
            for act in sorted(record.activities or [], key=lambda a: (a.sort_order, a.created_at or datetime.min))
        ]

        return {
            "id": record.id,
            "misCode": record.mis_code,
            "userId": record.user_id,
            "ownerName": (owner.name or owner.username) if owner else "Unknown",
            "ownerUsername": owner.username if owner else "",
            "ownerEmployeeId": emp.employee_id if emp else None,
            "ownerMisRole": owner_mis_role or "MIS_EMPLOYEE",
            "departmentId": record.department_id,
            "departmentCode": dept.code if dept else None,
            "departmentName": dept.name if dept else None,
            "misDate": record.mis_date,
            "workflowStatus": record.workflow_status,
            "reopenScope": record.reopen_scope,
            "reopenReason": record.reopen_reason,
            "reopenedById": record.reopened_by_id,
            "reopenedByName": (record.reopened_by.name or record.reopened_by.username) if record.reopened_by else None,
            "reopenedAt": serialize_utc_timestamp(record.reopened_at),
            "submittedAt": serialize_utc_timestamp(record.submitted_at),
            "statusRemarksSubmittedAt": serialize_utc_timestamp(record.status_remarks_submitted_at),
            "resubmittedAt": serialize_utc_timestamp(record.resubmitted_at),
            "createdAt": serialize_utc_timestamp(record.created_at),
            "updatedAt": serialize_utc_timestamp(record.updated_at),
            "canReopen": can_reopen,
            **flags,
            "activities": activities_data,
        }

    # =========================================================================
    # 3. 45-DAY INDIVIDUAL AUDIT HISTORY LOGGING & CLEANUP
    # =========================================================================

    def _log_history(
        self,
        record: MisRecord,
        changed_by_id: str,
        action: str,
        field_name: Optional[str] = None,
        previous_value: Optional[Any] = None,
        new_value: Optional[Any] = None,
        details: Optional[str] = None,
        activity_id: Optional[str] = None,
    ) -> MisHistory:
        now = datetime.now(timezone.utc)
        expires = now + timedelta(days=HISTORY_RETENTION_DAYS)

        def _stringify(val: Any) -> Optional[str]:
            if val is None:
                return None
            if isinstance(val, (dict, list)):
                return json.dumps(val, ensure_ascii=False)
            return str(val)

        entry = MisHistory(
            mis_record_id=record.id,
            activity_id=activity_id,
            owner_user_id=record.user_id,
            changed_by_id=changed_by_id,
            action=action,
            field_name=field_name,
            previous_value=_stringify(previous_value),
            new_value=_stringify(new_value),
            details=details,
            created_at=now,
            expires_at=expires,
        )
        self.db.add(entry)
        return entry

    def purge_expired_history(self) -> int:
        """
        Deletes ONLY individual history rows whose own 45-day retention period has passed.
        Never wipes history wholesale daily.
        """
        now = datetime.now(timezone.utc)
        deleted = self.db.query(MisHistory).filter(MisHistory.expires_at < now).delete(synchronize_session=False)
        if deleted:
            self.db.commit()
        return deleted

    # =========================================================================
    # 4. CORE RECORD OPERATIONS (OWNER ONLY)
    # =========================================================================

    def _generate_mis_code(self, mis_date: str) -> str:
        compact_date = mis_date.replace("-", "")
        count = self.db.query(MisRecord).filter(MisRecord.mis_date == mis_date).count() + 1
        candidate = f"MIS-{compact_date}-{count:04d}"
        while self.db.query(MisRecord).filter(MisRecord.mis_code == candidate).first():
            count += 1
            candidate = f"MIS-{compact_date}-{count:04d}"
        return candidate

    def _require_owner_department(self, actor_ctx: Dict[str, Any]) -> Department:
        if actor_ctx["departmentId"]:
            dept = self.db.query(Department).filter(Department.id == actor_ctx["departmentId"]).first()
            if dept:
                return dept
        raise ValidationError(
            "You are not yet mapped to an MIS Department (Lab, IT, or Admin). "
            "Please ask the MIS Admin, Director, or IT Admin to assign your MIS department."
        )

    def create_or_save_draft(self, actor_ctx: Dict[str, Any], payload: dict) -> Dict[str, Any]:
        today = actor_ctx["todayIst"]
        mis_date = (payload.get("misDate") or today).strip()
        try:
            datetime.strptime(mis_date, "%Y-%m-%d")
        except ValueError:
            raise ValidationError("Invalid misDate format. Expected YYYY-MM-DD.")

        existing = self.db.query(MisRecord).filter(
            MisRecord.user_id == actor_ctx["userId"],
            MisRecord.mis_date == mis_date
        ).first()

        if existing:
            # Update existing if Draft or Reopened
            return self.update_activities(actor_ctx, existing.id, payload, submit_after=bool(payload.get("submit")))

        # New creation: cannot create future-date or past-date MIS directly
        if mis_date > today:
            raise ValidationError(
                f"Cannot create or submit MIS for future date {mis_date}. Only today's MIS ({today}) is allowed."
            )

        if mis_date < today:
            raise ValidationError(
                f"Cannot create a new MIS for past date {mis_date} after 12:00 AM IST reset. "
                "Please ask your senior or Director to unlock/reopen that date for you."
            )

        dept = self._require_owner_department(actor_ctx)
        activities_in = payload.get("activities") or []
        if not activities_in:
            raise ValidationError("At least one planned activity is required.")

        now = datetime.now(timezone.utc)
        submit_now = bool(payload.get("submit"))

        record = MisRecord(
            mis_code=self._generate_mis_code(mis_date),
            user_id=actor_ctx["userId"],
            department_id=dept.id,
            mis_date=mis_date,
            workflow_status="Submitted" if submit_now else "Draft",
            submitted_at=now if submit_now else None,
        )
        self.db.add(record)
        self.db.flush()

        created_acts = []
        for idx, item in enumerate(activities_in, start=1):
            text = (item.get("plannedActivity") or "").strip()
            if not text:
                raise ValidationError(f"Planned activity text is required for row #{idx}.")
            status_val = item.get("activityStatus") or "Pending"
            if status_val not in MIS_ACTIVITY_STATUSES:
                raise ValidationError(f"Invalid activity status '{status_val}'.")
            act = MisActivity(
                mis_record_id=record.id,
                sort_order=item.get("sortOrder") or idx,
                planned_activity=text,
                activity_status=status_val,
                remarks=(item.get("remarks") or "").strip() or None,
            )
            self.db.add(act)
            created_acts.append(act)

        self.db.flush()
        if submit_now:
            self._log_history(
                record=record,
                changed_by_id=actor_ctx["userId"],
                action="SUBMITTED",
                field_name="workflow_status",
                previous_value="Draft",
                new_value="Submitted",
                details=f"Initial MIS submitted with {len(created_acts)} planned activit{'y' if len(created_acts) == 1 else 'ies'}.",
            )

        self.db.commit()
        self.db.refresh(record)
        return self.serialize_record(record, actor_ctx)

    def update_activities(self, actor_ctx: Dict[str, Any], record_id: str, payload: dict, submit_after: bool = False) -> Dict[str, Any]:
        record = self.db.query(MisRecord).filter(MisRecord.id == record_id).first()
        if not record:
            raise NotFoundError("MIS record not found.")

        # STRICT OWNERSHIP CHECK: Nobody except owner can edit!
        if str(record.user_id) != str(actor_ctx["userId"]):
            raise PermissionDeniedError(
                "Strict ownership rule: Only the MIS owner can edit or submit their own MIS."
            )

        flags = self.compute_record_flags(record, actor_ctx["userId"], actor_ctx["todayIst"])
        if not flags["canEditActivities"]:
            raise PermissionDeniedError(
                flags["lockReason"] or "Planned activities are currently locked and cannot be edited."
            )

        activities_in = payload.get("activities") or []
        if not activities_in:
            raise ValidationError("At least one planned activity is required.")

        existing_by_id = {a.id: a for a in (record.activities or [])}
        seen_ids = set()
        was_submitted_previously = record.submitted_at is not None

        for idx, item in enumerate(activities_in, start=1):
            act_id = item.get("id")
            text = (item.get("plannedActivity") or "").strip()
            if not text:
                raise ValidationError(f"Planned activity text cannot be empty (row #{idx}).")
            status_val = item.get("activityStatus") or "Pending"
            if status_val not in MIS_ACTIVITY_STATUSES:
                raise ValidationError(f"Invalid activity status '{status_val}'.")
            remarks_val = (item.get("remarks") or "").strip() or None
            sort_ord = item.get("sortOrder") or idx

            if act_id and act_id in existing_by_id:
                act = existing_by_id[act_id]
                seen_ids.add(act_id)
                if was_submitted_previously:
                    if act.planned_activity != text:
                        self._log_history(
                            record=record,
                            changed_by_id=actor_ctx["userId"],
                            action="ACTIVITY_UPDATED",
                            field_name="planned_activity",
                            previous_value=act.planned_activity,
                            new_value=text,
                            details="Planned activity corrected by owner after reopen",
                            activity_id=act.id,
                        )
                    if flags["canEditStatusRemarks"]:
                        if act.activity_status != status_val:
                            self._log_history(
                                record=record,
                                changed_by_id=actor_ctx["userId"],
                                action="STATUS_UPDATED",
                                field_name="activity_status",
                                previous_value=act.activity_status,
                                new_value=status_val,
                                details=f"Status updated on activity '{text[:60]}'",
                                activity_id=act.id,
                            )
                        if (act.remarks or "") != (remarks_val or ""):
                            self._log_history(
                                record=record,
                                changed_by_id=actor_ctx["userId"],
                                action="REMARKS_UPDATED",
                                field_name="remarks",
                                previous_value=act.remarks or "",
                                new_value=remarks_val or "",
                                details=f"Remarks updated on activity '{text[:60]}'",
                                activity_id=act.id,
                            )
                act.planned_activity = text
                act.sort_order = sort_ord
                if flags["canEditStatusRemarks"]:
                    act.activity_status = status_val
                    act.remarks = remarks_val
            else:
                new_act = MisActivity(
                    mis_record_id=record.id,
                    sort_order=sort_ord,
                    planned_activity=text,
                    activity_status=status_val,
                    remarks=remarks_val,
                )
                self.db.add(new_act)
                self.db.flush()
                if was_submitted_previously:
                    self._log_history(
                        record=record,
                        changed_by_id=actor_ctx["userId"],
                        action="ACTIVITY_ADDED",
                        field_name="planned_activity",
                        previous_value=None,
                        new_value=text,
                        details="Planned activity added by owner after reopen",
                        activity_id=new_act.id,
                    )

        # Handle removed activities
        for old_id, old_act in list(existing_by_id.items()):
            if old_id not in seen_ids:
                if was_submitted_previously:
                    self._log_history(
                        record=record,
                        changed_by_id=actor_ctx["userId"],
                        action="ACTIVITY_DELETED",
                        field_name="planned_activity",
                        previous_value=old_act.planned_activity,
                        new_value=None,
                        details="Planned activity removed by owner after reopen",
                        activity_id=old_act.id,
                    )
                self.db.delete(old_act)

        if submit_after:
            self._apply_submit_transition(record, actor_ctx)

        self.db.commit()
        self.db.refresh(record)
        return self.serialize_record(record, actor_ctx)

    def update_status_and_remarks(self, actor_ctx: Dict[str, Any], record_id: str, payload: dict) -> Dict[str, Any]:
        """
        Owner-only endpoint for updating Activity Status and Remarks:
        - Allowed on same day (mis_date == today_ist) until 11:59:59 PM IST even when Submitted/Resubmitted.
        - Automatically closes at 12:00 AM IST on next day.
        - Allowed on past dates ONLY if reopened by senior (`workflow_status == 'Reopened for Correction'` and `reopen_scope == 'STATUS_REMARKS'`).
        - Logs exact before/after diffs to 45-day audit history if already submitted previously.
        """
        record = self.db.query(MisRecord).filter(MisRecord.id == record_id).first()
        if not record:
            raise NotFoundError("MIS record not found.")

        if str(record.user_id) != str(actor_ctx["userId"]):
            raise PermissionDeniedError(
                "Strict ownership rule: Only the MIS owner can update their own Status and Remarks."
            )

        flags = self.compute_record_flags(record, actor_ctx["userId"], actor_ctx["todayIst"])
        if not flags["canEditStatusRemarks"]:
            raise PermissionDeniedError(
                flags["lockReason"] or "Status and Remarks are locked for this date. Ask your senior to reopen."
            )

        items = payload.get("items") or []
        by_id = {a.id: a for a in (record.activities or [])}
        was_submitted_previously = record.submitted_at is not None

        for item in items:
            act_id = item.get("activityId")
            act = by_id.get(act_id)
            if not act:
                raise NotFoundError(f"Activity '{act_id}' not found in this MIS record.")
            new_status = item.get("activityStatus")
            if new_status not in MIS_ACTIVITY_STATUSES:
                raise ValidationError(f"Invalid activity status '{new_status}'.")
            new_remarks = (item.get("remarks") or "").strip() or None

            if was_submitted_previously:
                if act.activity_status != new_status:
                    self._log_history(
                        record=record,
                        changed_by_id=actor_ctx["userId"],
                        action="STATUS_UPDATED",
                        field_name="activity_status",
                        previous_value=act.activity_status,
                        new_value=new_status,
                        details=f"Status changed on activity '{act.planned_activity[:60]}'",
                        activity_id=act.id,
                    )
                if (act.remarks or "") != (new_remarks or ""):
                    self._log_history(
                        record=record,
                        changed_by_id=actor_ctx["userId"],
                        action="REMARKS_UPDATED",
                        field_name="remarks",
                        previous_value=act.remarks or "",
                        new_value=new_remarks or "",
                        details=f"Remarks changed on activity '{act.planned_activity[:60]}'",
                        activity_id=act.id,
                    )

            act.activity_status = new_status
            act.remarks = new_remarks

        submit_sr = bool(payload.get("submit", True))
        if submit_sr:
            now = datetime.now(timezone.utc)
            record.status_remarks_submitted_at = now
            if record.workflow_status == "Reopened for Correction":
                record.workflow_status = "Resubmitted"
                record.resubmitted_at = now
                record.reopen_scope = None
                self._log_history(
                    record=record,
                    changed_by_id=actor_ctx["userId"],
                    action="RESUBMITTED",
                    field_name="workflow_status",
                    previous_value="Reopened for Correction",
                    new_value="Resubmitted",
                    details="Status & Remarks resubmitted and locked by owner.",
                )
            else:
                self._log_history(
                    record=record,
                    changed_by_id=actor_ctx["userId"],
                    action="STATUS_REMARKS_SUBMITTED",
                    field_name="status_remarks_submitted_at",
                    previous_value=None,
                    new_value=serialize_utc_timestamp(now),
                    details="Status & Remarks submitted and locked by owner.",
                )

        self.db.commit()
        self.db.refresh(record)
        return self.serialize_record(record, actor_ctx)

    def _apply_submit_transition(self, record: MisRecord, actor_ctx: Dict[str, Any]) -> None:
        now = datetime.now(timezone.utc)
        prev_status = record.workflow_status

        if prev_status == "Draft":
            if record.mis_date > actor_ctx["todayIst"]:
                raise PermissionDeniedError("Cannot submit MIS for a future date.")
            if record.mis_date < actor_ctx["todayIst"]:
                raise PermissionDeniedError("Past-date Draft cannot be submitted after 12:00 AM IST without senior reopen.")
            record.workflow_status = "Submitted"
            record.submitted_at = now
            self._log_history(
                record=record,
                changed_by_id=actor_ctx["userId"],
                action="SUBMITTED",
                field_name="workflow_status",
                previous_value="Draft",
                new_value="Submitted",
                details=f"MIS submitted by owner with {len(record.activities or [])} activities.",
            )
        elif prev_status == "Reopened for Correction":
            record.workflow_status = "Resubmitted"
            record.resubmitted_at = now
            prev_scope = record.reopen_scope
            record.reopen_scope = None
            if not record.submitted_at:
                record.submitted_at = now
            self._log_history(
                record=record,
                changed_by_id=actor_ctx["userId"],
                action="RESUBMITTED",
                field_name="workflow_status",
                previous_value="Reopened for Correction",
                new_value="Resubmitted",
                details=f"MIS resubmitted by owner after {prev_scope or 'correction'} reopen.",
            )
        else:
            raise ValidationError(f"MIS in status '{prev_status}' cannot be submitted.")

    def submit_or_resubmit(self, actor_ctx: Dict[str, Any], record_id: str) -> Dict[str, Any]:
        record = self.db.query(MisRecord).filter(MisRecord.id == record_id).first()
        if not record:
            raise NotFoundError("MIS record not found.")

        if str(record.user_id) != str(actor_ctx["userId"]):
            raise PermissionDeniedError(
                "Strict ownership rule: Only the MIS owner can submit or resubmit their own MIS."
            )

        if not (record.activities or []):
            raise ValidationError("At least one planned activity is required before submitting.")

        self._apply_submit_transition(record, actor_ctx)
        self.db.commit()
        self.db.refresh(record)
        return self.serialize_record(record, actor_ctx)

    # =========================================================================
    # 5. SENIOR REOPEN & MISSED PAST DATE UNLOCK
    # =========================================================================

    def reopen_record(self, actor_ctx: Dict[str, Any], record_id: str, reopen_scope: str, reason: Optional[str] = None) -> Dict[str, Any]:
        record = self.db.query(MisRecord).filter(MisRecord.id == record_id).first()
        if not record:
            raise NotFoundError("MIS record not found.")

        allowed, deny_reason = self._can_actor_reopen_record(actor_ctx, record)
        if not allowed:
            raise PermissionDeniedError(deny_reason)

        scope_clean = (reopen_scope or "").strip().upper()
        if scope_clean not in MIS_REOPEN_SCOPES:
            raise ValidationError("Reopen scope must be either 'ACTIVITY' or 'STATUS_REMARKS'.")

        prev_status = record.workflow_status
        now = datetime.now(timezone.utc)
        record.workflow_status = "Reopened for Correction"
        record.reopen_scope = scope_clean
        record.reopen_reason = (reason or "").strip() or None
        record.reopened_by_id = actor_ctx["userId"]
        record.reopened_at = now
        if scope_clean == "STATUS_REMARKS":
            record.status_remarks_submitted_at = None

        scope_label = "Planned Activities" if scope_clean == "ACTIVITY" else "Status & Remarks"
        self._log_history(
            record=record,
            changed_by_id=actor_ctx["userId"],
            action="REOPENED",
            field_name="workflow_status",
            previous_value=prev_status,
            new_value=f"Reopened for Correction ({scope_label})",
            details=record.reopen_reason or f"Reopened by {actor_ctx['name']} for {scope_label}.",
        )

        self.db.commit()
        self.db.refresh(record)
        return self.serialize_record(record, actor_ctx)

    def unlock_missed_past_date(
        self,
        actor_ctx: Dict[str, Any],
        target_user_id: str,
        mis_date: str,
        reopen_scope: str = "ACTIVITY",
        reason: Optional[str] = None
    ) -> Dict[str, Any]:
        """
        Allows a senior to unlock/create a Reopened MIS slot for a past date if the employee missed submitting one.
        Respects strict self-reopen and IT_ADMIN/DIRECTOR rules.
        """
        try:
            datetime.strptime(mis_date, "%Y-%m-%d")
        except ValueError:
            raise ValidationError("Invalid misDate format. Expected YYYY-MM-DD.")

        if mis_date > actor_ctx["todayIst"]:
            raise ValidationError(f"Cannot unlock a future date ({mis_date}).")

        if str(target_user_id) == str(actor_ctx["userId"]):
            raise PermissionDeniedError("You cannot unlock or reopen your own MIS date.")

        target_user = self.db.query(User).filter(User.id == target_user_id, User.is_hard_deleted == False).first()
        if not target_user:
            raise NotFoundError("Target user not found.")

        existing = self.db.query(MisRecord).filter(
            MisRecord.user_id == target_user.id,
            MisRecord.mis_date == mis_date
        ).first()
        if existing:
            return self.reopen_record(actor_ctx, existing.id, reopen_scope, reason)

        # Verify target user's department & hierarchy
        target_profile = self.db.query(MisUserProfile).filter(MisUserProfile.user_id == target_user.id).first()
        if not target_profile:
            raise ValidationError("Target user is not mapped to an MIS department.")

        temp_rec = MisRecord(
            id="temp",
            mis_code="temp",
            user_id=target_user.id,
            owner=target_user,
            department_id=target_profile.department_id,
            mis_date=mis_date,
            workflow_status="Submitted",
        )
        allowed, deny_reason = self._can_actor_reopen_record(actor_ctx, temp_rec)
        if not allowed:
            raise PermissionDeniedError(deny_reason)

        scope_clean = (reopen_scope or "ACTIVITY").strip().upper()
        if scope_clean not in MIS_REOPEN_SCOPES:
            raise ValidationError("Reopen scope must be 'ACTIVITY' or 'STATUS_REMARKS'.")

        now = datetime.now(timezone.utc)
        rec = MisRecord(
            mis_code=self._generate_mis_code(mis_date),
            user_id=target_user.id,
            department_id=target_profile.department_id,
            mis_date=mis_date,
            workflow_status="Reopened for Correction",
            reopen_scope=scope_clean,
            reopen_reason=(reason or "").strip() or "Unlocked missed MIS date by senior.",
            reopened_by_id=actor_ctx["userId"],
            reopened_at=now,
        )
        self.db.add(rec)
        self.db.flush()

        self._log_history(
            record=rec,
            changed_by_id=actor_ctx["userId"],
            action="REOPENED",
            field_name="workflow_status",
            previous_value="Missing / Not Submitted",
            new_value=f"Reopened for Correction ({scope_clean})",
            details=rec.reopen_reason,
        )
        self.db.commit()
        self.db.refresh(rec)
        return self.serialize_record(rec, actor_ctx)

    # =========================================================================
    # 6. QUERY & CONSOLIDATED REPORT VIEWS
    # =========================================================================

    def list_my_records(self, actor_ctx: Dict[str, Any], from_date: Optional[str] = None, to_date: Optional[str] = None) -> List[Dict[str, Any]]:
        query = self.db.query(MisRecord).filter(MisRecord.user_id == actor_ctx["userId"])
        if from_date:
            query = query.filter(MisRecord.mis_date >= from_date)
        if to_date:
            query = query.filter(MisRecord.mis_date <= to_date)
        records = query.order_by(MisRecord.mis_date.desc()).all()
        return [self.serialize_record(r, actor_ctx) for r in records]

    def get_my_record_by_date(self, actor_ctx: Dict[str, Any], mis_date: str) -> Optional[Dict[str, Any]]:
        rec = self.db.query(MisRecord).filter(
            MisRecord.user_id == actor_ctx["userId"],
            MisRecord.mis_date == mis_date
        ).first()
        if not rec:
            return None
        return self.serialize_record(rec, actor_ctx)

    def get_record_by_id(self, actor_ctx: Dict[str, Any], record_id: str) -> Dict[str, Any]:
        rec = self.db.query(MisRecord).filter(MisRecord.id == record_id).first()
        if not rec:
            raise NotFoundError("MIS record not found.")
        if not self._can_actor_view_record(actor_ctx, rec):
            raise PermissionDeniedError("You do not have permission to view this MIS record.")
        return self.serialize_record(rec, actor_ctx)

    def list_visible_records(
        self,
        actor_ctx: Dict[str, Any],
        department_code: Optional[str] = None,
        user_id: Optional[str] = None,
        mis_date: Optional[str] = None,
        from_date: Optional[str] = None,
        to_date: Optional[str] = None,
        workflow_status: Optional[str] = None,
        scope: Optional[str] = None,  # 'employees' | 'admins' | 'all'
    ) -> List[Dict[str, Any]]:
        query = self.db.query(MisRecord).options(
            joinedload(MisRecord.owner),
            joinedload(MisRecord.department),
            joinedload(MisRecord.activities)
        )

        if department_code and department_code.upper() != "ALL":
            dept = self.resolve_mis_department(department_code)
            query = query.filter(MisRecord.department_id == dept.id)

        if user_id and user_id != "ALL":
            query = query.filter(MisRecord.user_id == user_id)
        if mis_date:
            query = query.filter(MisRecord.mis_date == mis_date)
        if from_date:
            query = query.filter(MisRecord.mis_date >= from_date)
        if to_date:
            query = query.filter(MisRecord.mis_date <= to_date)
        if workflow_status and workflow_status != "ALL":
            query = query.filter(MisRecord.workflow_status == workflow_status)

        records = query.order_by(MisRecord.mis_date.desc(), MisRecord.created_at.desc()).all()

        filtered = []
        for r in records:
            if not self._can_actor_view_record(actor_ctx, r):
                continue
            # Exclude self in senior review lists unless specifically requested or manager 'all'
            owner = r.owner
            owner_role = self._get_user_mis_role_code(owner) if owner else "MIS_EMPLOYEE"
            if scope == "admins":
                owner_dir, owner_it = self._get_user_global_flags(owner) if owner else (False, False)
                if owner_role not in ("MIS_DEPT_ADMIN", "MIS_MANAGER", "MIS_ADMIN") and not owner_it:
                    continue
            elif scope == "employees":
                owner_dir, owner_it = self._get_user_global_flags(owner) if owner else (False, False)
                if owner_role != "MIS_EMPLOYEE" or owner_dir or owner_it:
                    continue
            filtered.append(self.serialize_record(r, actor_ctx))

        return filtered

    def get_consolidated_daily_report(
        self,
        actor_ctx: Dict[str, Any],
        mis_date: str,
        department_code: Optional[str] = None,
    ) -> Dict[str, Any]:
        """
        Generates the Daily Work Plan & Update Report structure matching REVY's Excel sample:
        - Grouped by Department (Lab, IT, Admin) and Employee ("Assigned To")
        - Numbered planned activities (1, 2, 3...) + Progress Update + Remarks
        - Followed by the Absence block (Employee Name | Reason | Informed Yes/No)
        """
        depts = self.ensure_mis_departments()
        if actor_ctx["isEmployee"]:
            # Employee only sees own row and no other employees
            rec = self.get_my_record_by_date(actor_ctx, mis_date)
            my_absences = self.db.query(MisAbsence).filter(
                MisAbsence.user_id == actor_ctx["userId"],
                MisAbsence.absence_date == mis_date
            ).all()
            return {
                "misDate": mis_date,
                "departments": [
                    {
                        "departmentCode": actor_ctx["departmentCode"] or "LAB",
                        "departmentName": actor_ctx["departmentName"] or "My Department",
                        "entries": [rec] if rec else [],
                    }
                ],
                "absences": [self._serialize_absence(a) for a in my_absences],
            }

        target_dept_codes: List[str] = []
        if actor_ctx["isDeptAdmin"]:
            if not actor_ctx["departmentCode"]:
                return {"misDate": mis_date, "departments": [], "absences": []}
            if department_code and department_code.upper() not in ("ALL", actor_ctx["departmentCode"]):
                raise PermissionDeniedError("Department Admins can only view their own department report.")
            target_dept_codes = [actor_ctx["departmentCode"]]
        else:
            if department_code and department_code.upper() != "ALL":
                d = self.resolve_mis_department(department_code)
                target_dept_codes = [d.code]
            else:
                target_dept_codes = ["LAB", "IT", "ADMIN"]

        records = self.list_visible_records(
            actor_ctx=actor_ctx,
            department_code=target_dept_codes[0] if len(target_dept_codes) == 1 else "ALL",
            mis_date=mis_date,
        )

        dept_groups = []
        for code in target_dept_codes:
            d_obj = depts[code]
            entries = [r for r in records if r.get("departmentCode") == code]
            entries.sort(key=lambda x: (x.get("ownerName") or "").lower())
            dept_groups.append({
                "departmentId": d_obj.id,
                "departmentCode": d_obj.code,
                "departmentName": d_obj.name,
                "entries": entries,
            })

        # Absences for that date
        abs_query = self.db.query(MisAbsence).filter(MisAbsence.absence_date == mis_date)
        if actor_ctx["isDeptAdmin"] and actor_ctx["departmentId"]:
            abs_query = abs_query.filter(MisAbsence.department_id == actor_ctx["departmentId"])
        elif len(target_dept_codes) == 1:
            abs_query = abs_query.filter(MisAbsence.department_id == depts[target_dept_codes[0]].id)
        absences = [self._serialize_absence(a) for a in abs_query.order_by(MisAbsence.created_at.asc()).all()]

        return {
            "misDate": mis_date,
            "departments": dept_groups,
            "absences": absences,
        }

    # =========================================================================
    # 7. MANAGER-ONLY 45-DAY EDIT / AUDIT HISTORY
    # =========================================================================

    def list_audit_history(
        self,
        actor_ctx: Dict[str, Any],
        department_code: Optional[str] = None,
        owner_user_id: Optional[str] = None,
        mis_date: Optional[str] = None,
        limit: int = 200,
    ) -> List[Dict[str, Any]]:
        if not actor_ctx["canViewAuditHistory"]:
            raise PermissionDeniedError(
                "Access denied: MIS History is strictly restricted to MIS Admin, Director, and IT Admin."
            )

        # Individual 45-day rolling cleanup
        self.purge_expired_history()

        now = datetime.now(timezone.utc)
        cutoff_45d = now - timedelta(days=HISTORY_RETENTION_DAYS)

        query = self.db.query(MisHistory).join(MisRecord, MisHistory.mis_record_id == MisRecord.id).filter(
            MisHistory.created_at >= cutoff_45d,
            MisHistory.expires_at >= now
        )

        if department_code and department_code.upper() != "ALL":
            dept = self.resolve_mis_department(department_code)
            query = query.filter(MisRecord.department_id == dept.id)

        if owner_user_id and owner_user_id != "ALL":
            query = query.filter(MisHistory.owner_user_id == owner_user_id)

        if mis_date:
            query = query.filter(MisRecord.mis_date == mis_date)

        rows = query.order_by(MisHistory.created_at.desc()).limit(limit).all()

        results = []
        for h in rows:
            rec = h.mis_record
            owner = h.owner
            actor = h.changed_by
            results.append({
                "id": h.id,
                "misRecordId": h.mis_record_id,
                "misCode": rec.mis_code if rec else None,
                "misDate": rec.mis_date if rec else None,
                "departmentName": rec.department.name if (rec and rec.department) else None,
                "departmentCode": rec.department.code if (rec and rec.department) else None,
                "ownerUserId": h.owner_user_id,
                "ownerName": (owner.name or owner.username) if owner else "Unknown",
                "changedById": h.changed_by_id,
                "changedByName": (actor.name or actor.username) if actor else "System",
                "action": h.action,
                "fieldName": h.field_name,
                "previousValue": h.previous_value,
                "newValue": h.new_value,
                "details": h.details,
                "createdAt": serialize_utc_timestamp(h.created_at),
                "expiresAt": serialize_utc_timestamp(h.expires_at),
            })
        return results

    # =========================================================================
    # 8. DIRECTOR ABSENCE MARKING (NO LEAVE INTEGRATION CURRENTLY)
    # =========================================================================

    def _serialize_absence(self, a: MisAbsence) -> Dict[str, Any]:
        return {
            "id": a.id,
            "userId": a.user_id,
            "employeeName": (a.user.name or a.user.username) if a.user else "Unknown",
            "employeeId": a.user.employee.employee_id if (a.user and a.user.employee) else None,
            "departmentId": a.department_id,
            "departmentCode": a.department.code if a.department else None,
            "departmentName": a.department.name if a.department else None,
            "absenceDate": a.absence_date,
            "reason": a.reason,
            "preApproved": bool(a.pre_approved),
            "informedLabel": "Yes" if a.pre_approved else "No",
            "markedByName": (a.marked_by.name or a.marked_by.username) if a.marked_by else None,
            "createdAt": serialize_utc_timestamp(a.created_at),
        }

    def mark_absence(self, actor_ctx: Dict[str, Any], payload: dict) -> Dict[str, Any]:
        if not actor_ctx["canMarkAbsence"]:
            raise PermissionDeniedError("Only the Director or MIS Admin can mark employee absences in MIS.")

        target_user_id = payload.get("userId")
        absence_date = (payload.get("absenceDate") or "").strip()
        reason = (payload.get("reason") or "").strip()
        pre_approved = bool(payload.get("preApproved", False))

        if not reason:
            raise ValidationError("Absence reason is required.")
        try:
            datetime.strptime(absence_date, "%Y-%m-%d")
        except ValueError:
            raise ValidationError("Invalid absenceDate format. Expected YYYY-MM-DD.")

        target_user = self.db.query(User).filter(User.id == target_user_id, User.is_hard_deleted == False).first()
        if not target_user:
            raise NotFoundError("Target employee user not found.")

        profile = self.db.query(MisUserProfile).filter(MisUserProfile.user_id == target_user.id).first()
        if profile:
            dept_id = profile.department_id
        else:
            depts = self.ensure_mis_departments()
            dept_id = depts["ADMIN"].id

        existing = self.db.query(MisAbsence).filter(
            MisAbsence.user_id == target_user.id,
            MisAbsence.absence_date == absence_date
        ).first()

        if existing:
            existing.reason = reason
            existing.pre_approved = pre_approved
            existing.marked_by_id = actor_ctx["userId"]
            existing.department_id = dept_id
            absence_obj = existing
        else:
            absence_obj = MisAbsence(
                user_id=target_user.id,
                department_id=dept_id,
                absence_date=absence_date,
                reason=reason,
                pre_approved=pre_approved,
                marked_by_id=actor_ctx["userId"],
            )
            self.db.add(absence_obj)

        self.db.commit()
        self.db.refresh(absence_obj)
        return self._serialize_absence(absence_obj)

    def remove_absence(self, actor_ctx: Dict[str, Any], absence_id: str) -> Dict[str, Any]:
        if not actor_ctx["canMarkAbsence"]:
            raise PermissionDeniedError("Only the Director or MIS Admin can remove absence entries.")
        ab = self.db.query(MisAbsence).filter(MisAbsence.id == absence_id).first()
        if not ab:
            raise NotFoundError("Absence entry not found.")
        self.db.delete(ab)
        self.db.commit()
        return {"success": True, "message": "Absence entry removed."}

    # =========================================================================
    # 9. TEAM & DEPARTMENT ASSIGNMENT (USES EXISTING CENTRAL USERS ONLY)
    # =========================================================================

    def list_team_members(self, actor_ctx: Dict[str, Any], department_code: Optional[str] = None) -> List[Dict[str, Any]]:
        """
        Lists existing Central Users and their MIS department (Lab / IT / Admin) & MIS module role.
        Filtered by department_code when provided so Employee dropdowns reflect the selected department.
        """
        users = self.db.query(User).filter(User.is_hard_deleted == False, User.status == "active").order_by(User.name.asc()).all()
        profiles = {p.user_id: p for p in self.db.query(MisUserProfile).all()}

        result = []
        for u in users:
            prof = profiles.get(u.id)
            dept = prof.department if prof else None
            mis_role = self._get_user_mis_role_code(u)
            is_dir, is_it = self._get_user_global_flags(u)

            if department_code and department_code.upper() != "ALL":
                target_dept = self.resolve_mis_department(department_code)
                if not prof or str(prof.department_id) != str(target_dept.id):
                    continue

            result.append({
                "userId": u.id,
                "name": u.name or u.username,
                "username": u.username,
                "email": u.email,
                "employeeId": u.employee.employee_id if u.employee else None,
                "bmsDepartment": u.employee.department if u.employee else None,
                "designation": u.employee.designation if u.employee else None,
                "misDepartmentId": dept.id if dept else None,
                "misDepartmentCode": dept.code if dept else None,
                "misDepartmentName": dept.name if dept else None,
                "misRoleCode": mis_role or ("DIRECTOR" if is_dir else "IT_ADMIN" if is_it else None),
                "hasMisMembership": bool(mis_role or is_dir or is_it),
                "isDirector": is_dir,
                "isItAdmin": is_it,
            })
        return result

    def assign_user_to_mis_department(self, actor_ctx: Dict[str, Any], payload: dict) -> Dict[str, Any]:
        if not actor_ctx["canManageTeam"]:
            raise PermissionDeniedError("Only MIS Admin, Director, or IT Admin can configure MIS department assignments.")

        target_user_id = payload.get("userId")
        dept_identifier = payload.get("departmentCode")
        role_code = (payload.get("roleCode") or "MIS_EMPLOYEE").strip().upper()

        user = self.db.query(User).filter(User.id == target_user_id, User.is_hard_deleted == False).first()
        if not user:
            raise NotFoundError("Central user not found. Create the user in User Management first.")

        dept = self.resolve_mis_department(dept_identifier)

        # Upsert MisUserProfile
        profile = self.db.query(MisUserProfile).filter(MisUserProfile.user_id == user.id).first()
        if not profile:
            profile = MisUserProfile(user_id=user.id, department_id=dept.id, is_active=True)
            self.db.add(profile)
        else:
            profile.department_id = dept.id
            profile.is_active = True

        # Ensure MIS ModuleMembership & Role
        mis_mod = self.db.query(Module).filter(Module.code == "MIS").first()
        if mis_mod:
            mod_role = self.db.query(ModuleRole).filter(
                ModuleRole.module_id == mis_mod.id,
                ModuleRole.code == role_code
            ).first()
            if not mod_role:
                raise ValidationError(f"MIS role '{role_code}' is not configured.")

            mem = self.db.query(UserModuleMembership).filter(
                UserModuleMembership.user_id == user.id,
                UserModuleMembership.module_id == mis_mod.id
            ).first()
            if not mem:
                mem = UserModuleMembership(
                    user_id=user.id,
                    module_id=mis_mod.id,
                    role_id=mod_role.id,
                    is_active=True
                )
                self.db.add(mem)
            else:
                mem.role_id = mod_role.id
                mem.is_active = True

        self.db.commit()
        return {
            "success": True,
            "userId": user.id,
            "name": user.name or user.username,
            "departmentCode": dept.code,
            "departmentName": dept.name,
            "roleCode": role_code,
        }
