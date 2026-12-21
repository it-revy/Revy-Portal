import uuid
from datetime import datetime, timezone
from sqlalchemy import (
    Column,
    String,
    Integer,
    Text,
    Boolean,
    DateTime,
    ForeignKey,
    UniqueConstraint,
    Index
)
from sqlalchemy.orm import relationship
from app.core.database import Base


def generate_uuid():
    return str(uuid.uuid4())


MIS_DEPARTMENT_CODES = ("LAB", "IT", "ADMIN")
MIS_DEPARTMENT_NAMES = ("Lab", "IT", "Admin")

MIS_WORKFLOW_STATUSES = (
    "Draft",
    "Submitted",
    "Reopened for Correction",
    "Resubmitted",
    "Cancelled - On Leave",
)

MIS_REOPEN_SCOPES = ("ACTIVITY", "STATUS_REMARKS")

MIS_ACTIVITY_STATUSES = ("Pending", "In Progress", "Complete")


class MisUserProfile(Base):
    """
    Maps an existing Central User (without duplicating users/employees)
    to one of the 3 MIS departments: Lab, IT, or Admin.
    """
    __tablename__ = "mis_user_profiles"

    id = Column(String(36), primary_key=True, default=generate_uuid)
    user_id = Column(String(36), ForeignKey("users.id", ondelete="CASCADE"), unique=True, nullable=False, index=True)
    department_id = Column(String(36), ForeignKey("departments.id", ondelete="RESTRICT"), nullable=False, index=True)
    is_active = Column(Boolean, default=True, nullable=False)
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc), nullable=False)
    updated_at = Column(DateTime, default=lambda: datetime.now(timezone.utc), onupdate=lambda: datetime.now(timezone.utc), nullable=False)

    user = relationship("User", foreign_keys=[user_id], lazy="selectin")
    department = relationship("Department", foreign_keys=[department_id], lazy="selectin")


class MisRecord(Base):
    """
    Daily MIS submission record owned by a single user for a specific date (YYYY-MM-DD, Asia/Kolkata).
    Only the owner can edit/submit/resubmit this record; seniors can only review & reopen.
    """
    __tablename__ = "mis_records"

    id = Column(String(36), primary_key=True, default=generate_uuid)
    mis_code = Column(String(50), unique=True, index=True, nullable=False)
    user_id = Column(String(36), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    department_id = Column(String(36), ForeignKey("departments.id", ondelete="RESTRICT"), nullable=False, index=True)
    mis_date = Column(String(10), nullable=False, index=True)  # YYYY-MM-DD in Asia/Kolkata

    workflow_status = Column(String(50), default="Draft", nullable=False, index=True)
    reopen_scope = Column(String(30), nullable=True)  # ACTIVITY or STATUS_REMARKS
    reopen_reason = Column(Text, nullable=True)

    reopened_by_id = Column(String(36), ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    reopened_at = Column(DateTime, nullable=True)

    submitted_at = Column(DateTime, nullable=True)
    status_remarks_submitted_at = Column(DateTime, nullable=True)
    resubmitted_at = Column(DateTime, nullable=True)

    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc), nullable=False)
    updated_at = Column(DateTime, default=lambda: datetime.now(timezone.utc), onupdate=lambda: datetime.now(timezone.utc), nullable=False)

    __table_args__ = (
        UniqueConstraint("user_id", "mis_date", name="uq_mis_record_user_date"),
        Index("ix_mis_record_dept_date", "department_id", "mis_date"),
    )

    owner = relationship("User", foreign_keys=[user_id], lazy="selectin")
    department = relationship("Department", foreign_keys=[department_id], lazy="selectin")
    reopened_by = relationship("User", foreign_keys=[reopened_by_id], lazy="selectin")
    activities = relationship(
        "MisActivity",
        back_populates="mis_record",
        cascade="all, delete-orphan",
        order_by="MisActivity.sort_order.asc()",
        lazy="selectin"
    )
    history_entries = relationship(
        "MisHistory",
        back_populates="mis_record",
        cascade="all, delete-orphan",
        order_by="MisHistory.created_at.desc()",
        lazy="select"
    )


class MisActivity(Base):
    """
    Individual planned activity row belonging to a MisRecord.
    """
    __tablename__ = "mis_activities"

    id = Column(String(36), primary_key=True, default=generate_uuid)
    mis_record_id = Column(String(36), ForeignKey("mis_records.id", ondelete="CASCADE"), nullable=False, index=True)
    sort_order = Column(Integer, default=1, nullable=False)
    planned_activity = Column(Text, nullable=False)
    activity_status = Column(String(30), default="Pending", nullable=False)  # Pending, In Progress, Complete
    remarks = Column(Text, nullable=True)
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc), nullable=False)
    updated_at = Column(DateTime, default=lambda: datetime.now(timezone.utc), onupdate=lambda: datetime.now(timezone.utc), nullable=False)

    mis_record = relationship("MisRecord", back_populates="activities")


class MisHistory(Base):
    """
    Immutable audit & edit history for MIS records with individual 45-day rolling retention per row.
    Visible strictly to Manager, Director, and IT Admin (never employees or Department Admins).
    """
    __tablename__ = "mis_history"

    id = Column(String(36), primary_key=True, default=generate_uuid)
    mis_record_id = Column(String(36), ForeignKey("mis_records.id", ondelete="CASCADE"), nullable=False, index=True)
    activity_id = Column(String(36), nullable=True)
    owner_user_id = Column(String(36), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    changed_by_id = Column(String(36), ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True)

    action = Column(String(50), nullable=False, index=True)
    field_name = Column(String(100), nullable=True)
    previous_value = Column(Text, nullable=True)
    new_value = Column(Text, nullable=True)
    details = Column(Text, nullable=True)

    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc), nullable=False, index=True)
    expires_at = Column(DateTime, nullable=False, index=True)

    mis_record = relationship("MisRecord", back_populates="history_entries", lazy="selectin")
    owner = relationship("User", foreign_keys=[owner_user_id], lazy="selectin")
    changed_by = relationship("User", foreign_keys=[changed_by_id], lazy="selectin")


class MisAbsence(Base):
    """
    Daily Absence record for the REVY Daily Work Plan & Update Report bottom section:
    Employee Name | Reason | Pre-approved / Informed (Yes/No).
    Marked by Director (or Manager) while Leave integration is disabled.
    """
    __tablename__ = "mis_absences"

    id = Column(String(36), primary_key=True, default=generate_uuid)
    user_id = Column(String(36), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    department_id = Column(String(36), ForeignKey("departments.id", ondelete="RESTRICT"), nullable=False, index=True)
    absence_date = Column(String(10), nullable=False, index=True)  # YYYY-MM-DD
    reason = Column(Text, nullable=False)
    pre_approved = Column(Boolean, default=False, nullable=False)  # True=Yes, False=No
    marked_by_id = Column(String(36), ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc), nullable=False)
    updated_at = Column(DateTime, default=lambda: datetime.now(timezone.utc), onupdate=lambda: datetime.now(timezone.utc), nullable=False)

    __table_args__ = (
        UniqueConstraint("user_id", "absence_date", name="uq_mis_absence_user_date"),
        Index("ix_mis_absence_dept_date", "department_id", "absence_date"),
    )

    user = relationship("User", foreign_keys=[user_id], lazy="selectin")
    department = relationship("Department", foreign_keys=[department_id], lazy="selectin")
    marked_by = relationship("User", foreign_keys=[marked_by_id], lazy="selectin")
