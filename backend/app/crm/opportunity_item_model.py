import uuid
from datetime import datetime, timezone
from sqlalchemy import (
    Column,
    String,
    Text,
    Integer,
    Numeric,
    DateTime,
    ForeignKey,
    CheckConstraint,
)
from sqlalchemy.orm import relationship

from app.core.database import Base


def generate_uuid() -> str:
    return str(uuid.uuid4())


class OpportunityItem(Base):
    __tablename__ = "crm_opportunity_items"
    __table_args__ = (
        CheckConstraint("quantity >= 1", name="ck_crm_opportunity_item_qty_pos"),
    )

    id = Column(String(36), primary_key=True, default=generate_uuid)
    opportunity_id = Column(
        String(36),
        ForeignKey("crm_opportunities.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    service_id = Column(
        String(36),
        ForeignKey("crm_services.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    quantity = Column(Integer, nullable=False)
    unit_price = Column(Numeric(18, 4), nullable=False, default=0.0)
    total_price = Column(Numeric(18, 2), nullable=False, default=0.0)
    currency = Column(String(10), nullable=False, default="INR")
    description = Column(Text, nullable=True)

    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc), nullable=False)
    updated_at = Column(
        DateTime,
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
        nullable=False,
    )
    created_by_id = Column(String(36), ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    updated_by_id = Column(String(36), ForeignKey("users.id", ondelete="SET NULL"), nullable=True)

    opportunity = relationship("Opportunity", backref="opportunity_items")
    service = relationship("Service")
    created_by = relationship("User", foreign_keys=[created_by_id])
    updated_by = relationship("User", foreign_keys=[updated_by_id])
