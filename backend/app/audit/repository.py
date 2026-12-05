import uuid
from typing import List, Optional, Tuple
from datetime import datetime, timezone
from sqlalchemy.orm import Session
from sqlalchemy import or_, desc
from app.audit.model import AuditLog


class AuditRepository:
    def __init__(self, db: Session):
        self.db = db

    def create(
        self,
        action: str,
        application: str = "BREAKFAST",
        actor_user_id: Optional[str] = None,
        performed_by_employee_id: Optional[str] = None,
        performed_by_name: Optional[str] = None,
        role_used: Optional[str] = None,
        entity_type: Optional[str] = None,
        target_record_id: Optional[str] = None,
        target_employee_id: Optional[str] = None,
        target_employee_name: Optional[str] = None,
        version_reference: Optional[str] = None,
        reason: Optional[str] = None,
        details: Optional[str] = None,
        before_state: Optional[dict] = None,
        after_state: Optional[dict] = None,
        ip_address: Optional[str] = None,
        commit: bool = True,
    ) -> AuditLog:
        now_ts = int(datetime.now(timezone.utc).timestamp() * 1000)
        audit_id = f"AUD-{now_ts}-{str(uuid.uuid4())[:6]}"
        log = AuditLog(
            audit_id=audit_id,
            application=application,
            action=action,
            actor_user_id=actor_user_id,
            performed_by_employee_id=performed_by_employee_id,
            performed_by_name=performed_by_name,
            role_used=role_used,
            entity_type=entity_type,
            target_record_id=target_record_id,
            target_employee_id=target_employee_id,
            target_employee_name=target_employee_name,
            version_reference=version_reference,
            reason=reason,
            details=details,
            before_state=before_state,
            after_state=after_state,
            ip_address=ip_address,
            timestamp=datetime.now(timezone.utc),
        )
        self.db.add(log)
        if commit:
            self.db.commit()
            self.db.refresh(log)
        else:
            self.db.flush()
        return log

    def get_logs(
        self,
        action: Optional[str] = None,
        employee_id: Optional[str] = None,
        search: Optional[str] = None,
        limit: int = 100,
        application: Optional[str] = None,
        entity_type: Optional[str] = None,
        actor_user_id: Optional[str] = None,
        date_from: Optional[datetime] = None,
        date_to: Optional[datetime] = None,
        offset: int = 0,
        exclude_application: Optional[str] = None,
    ) -> List[AuditLog]:
        query, _ = self._build_filtered_query(
            action=action,
            employee_id=employee_id,
            search=search,
            application=application,
            entity_type=entity_type,
            actor_user_id=actor_user_id,
            date_from=date_from,
            date_to=date_to,
            exclude_application=exclude_application,
        )
        return query.order_by(desc(AuditLog.timestamp)).offset(offset).limit(limit).all()

    def get_logs_paginated(
        self,
        application: str = "CRM",
        action: Optional[str] = None,
        entity_type: Optional[str] = None,
        actor_user_id: Optional[str] = None,
        search: Optional[str] = None,
        date_from: Optional[datetime] = None,
        date_to: Optional[datetime] = None,
        limit: int = 50,
        offset: int = 0,
    ) -> Tuple[List[AuditLog], int]:
        query, _ = self._build_filtered_query(
            action=action,
            search=search,
            application=application,
            entity_type=entity_type,
            actor_user_id=actor_user_id,
            date_from=date_from,
            date_to=date_to,
        )
        total = query.count()
        items = query.order_by(desc(AuditLog.timestamp)).offset(offset).limit(limit).all()
        return items, total

    def _build_filtered_query(
        self,
        action: Optional[str] = None,
        employee_id: Optional[str] = None,
        search: Optional[str] = None,
        application: Optional[str] = None,
        entity_type: Optional[str] = None,
        actor_user_id: Optional[str] = None,
        date_from: Optional[datetime] = None,
        date_to: Optional[datetime] = None,
        exclude_application: Optional[str] = None,
    ):
        query = self.db.query(AuditLog)

        if application:
            query = query.filter(AuditLog.application == application)
        if exclude_application:
            query = query.filter(
                or_(
                    AuditLog.application.is_(None),
                    AuditLog.application != exclude_application,
                )
            )

        if action and action != "ALL":
            query = query.filter(AuditLog.action == action)

        if entity_type and entity_type != "ALL":
            query = query.filter(AuditLog.entity_type == entity_type)

        if actor_user_id:
            query = query.filter(AuditLog.actor_user_id == actor_user_id)

        if employee_id:
            query = query.filter(AuditLog.performed_by_employee_id == employee_id.upper())

        if date_from:
            query = query.filter(AuditLog.timestamp >= date_from)

        if date_to:
            query = query.filter(AuditLog.timestamp <= date_to)

        if search and search.strip():
            s = f"%{search.strip()}%"
            query = query.filter(
                or_(
                    AuditLog.audit_id.ilike(s),
                    AuditLog.action.ilike(s),
                    AuditLog.entity_type.ilike(s),
                    AuditLog.performed_by_employee_id.ilike(s),
                    AuditLog.performed_by_name.ilike(s),
                    AuditLog.role_used.ilike(s),
                    AuditLog.target_record_id.ilike(s),
                    AuditLog.version_reference.ilike(s),
                    AuditLog.reason.ilike(s),
                    AuditLog.target_employee_id.ilike(s),
                    AuditLog.target_employee_name.ilike(s),
                    AuditLog.details.ilike(s),
                )
            )

        return query, None
