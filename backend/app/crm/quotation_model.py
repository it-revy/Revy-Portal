import uuid
from datetime import datetime, timezone
from sqlalchemy import (
    Column,
    String,
    Text,
    Numeric,
    Integer,
    Boolean,
    Date,
    DateTime,
    ForeignKey,
    UniqueConstraint,
    CheckConstraint,
)
from sqlalchemy.orm import relationship

from app.core.database import Base


def generate_uuid() -> str:
    return str(uuid.uuid4())


class PriceList(Base):
    __tablename__ = "crm_price_lists"

    id = Column(String(36), primary_key=True, default=generate_uuid)
    price_list_id = Column(String(50), unique=True, nullable=True, index=True)
    name = Column(String(255), nullable=False, unique=True, index=True)
    start_date = Column(Date, nullable=True, index=True)
    end_date = Column(Date, nullable=True, index=True)
    currency_id = Column(String(36), ForeignKey("crm_currencies.id", ondelete="RESTRICT"), nullable=True, index=True)
    currency = Column(String(10), nullable=False, default="INR")
    is_active = Column(Boolean, nullable=False, default=True, index=True)

    created_by_id = Column(String(36), ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    updated_by_id = Column(String(36), ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc), nullable=False)
    updated_at = Column(DateTime, default=lambda: datetime.now(timezone.utc), onupdate=lambda: datetime.now(timezone.utc), nullable=False)

    items = relationship("PriceListItem", back_populates="price_list", cascade="all, delete-orphan")
    currency_rel = relationship("Currency", foreign_keys=[currency_id])
    created_by = relationship("User", foreign_keys=[created_by_id])
    updated_by = relationship("User", foreign_keys=[updated_by_id])


class PriceListItem(Base):
    __tablename__ = "crm_price_list_items"
    __table_args__ = (
        UniqueConstraint("price_list_id", "service_id", name="uq_crm_price_list_service"),
        CheckConstraint("rate >= 0", name="ck_crm_price_list_item_rate_non_neg"),
    )

    id = Column(String(36), primary_key=True, default=generate_uuid)
    price_list_id = Column(String(36), ForeignKey("crm_price_lists.id", ondelete="CASCADE"), nullable=False, index=True)
    service_id = Column(String(36), ForeignKey("crm_services.id", ondelete="RESTRICT"), nullable=False, index=True)
    rate = Column(Numeric(18, 4), nullable=False, default=0.0)
    description = Column(Text, nullable=True)
    is_active = Column(Boolean, nullable=False, default=True)

    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc), nullable=False)
    updated_at = Column(DateTime, default=lambda: datetime.now(timezone.utc), onupdate=lambda: datetime.now(timezone.utc), nullable=False)

    price_list = relationship("PriceList", back_populates="items")
    service = relationship("Service")


class Quotation(Base):
    __tablename__ = "crm_quotations"
    __table_args__ = (
        CheckConstraint("total_amount >= 0", name="ck_crm_quotation_total_non_neg"),
    )

    id = Column(String(36), primary_key=True, default=generate_uuid)
    quotation_id = Column(String(50), unique=True, nullable=False, index=True)
    opportunity_id = Column(String(36), ForeignKey("crm_opportunities.id", ondelete="RESTRICT"), nullable=False, index=True)
    account_id = Column(String(36), ForeignKey("accounts.id", ondelete="SET NULL"), nullable=True, index=True)
    price_list_id = Column(String(36), ForeignKey("crm_price_lists.id", ondelete="RESTRICT"), nullable=True, index=True)

    currency = Column(String(10), nullable=False, default="INR")
    title = Column(String(255), nullable=True)
    notes = Column(Text, nullable=True)
    total_amount = Column(Numeric(18, 2), nullable=False, default=0.0)

    created_by_id = Column(String(36), ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    updated_by_id = Column(String(36), ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc), nullable=False, index=True)
    updated_at = Column(DateTime, default=lambda: datetime.now(timezone.utc), onupdate=lambda: datetime.now(timezone.utc), nullable=False)

    opportunity = relationship("Opportunity", backref="quotation_records")
    account = relationship("Account", backref="quotation_records")
    price_list = relationship("PriceList")
    items = relationship(
        "QuotationItem",
        back_populates="quotation",
        cascade="all, delete-orphan",
        order_by="QuotationItem.sort_order",
    )
    created_by = relationship("User", foreign_keys=[created_by_id])
    updated_by = relationship("User", foreign_keys=[updated_by_id])


class QuotationItem(Base):
    __tablename__ = "crm_quotation_items"
    __table_args__ = (
        CheckConstraint("quantity > 0", name="ck_crm_quotation_item_qty_pos"),
        CheckConstraint("rate >= 0", name="ck_crm_quotation_item_rate_non_neg"),
        CheckConstraint("total_amount >= 0", name="ck_crm_quotation_item_total_non_neg"),
    )

    id = Column(String(36), primary_key=True, default=generate_uuid)
    quotation_id = Column(String(36), ForeignKey("crm_quotations.id", ondelete="CASCADE"), nullable=False, index=True)
    service_id = Column(String(36), ForeignKey("crm_services.id", ondelete="RESTRICT"), nullable=False, index=True)

    service_name = Column(String(255), nullable=False)
    description = Column(Text, nullable=True)
    quantity = Column(Numeric(18, 4), nullable=False, default=1)
    rate = Column(Numeric(18, 4), nullable=False, default=0.0)
    total_amount = Column(Numeric(18, 2), nullable=False, default=0.0)
    sort_order = Column(Integer, nullable=False, default=0)

    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc), nullable=False)
    updated_at = Column(DateTime, default=lambda: datetime.now(timezone.utc), onupdate=lambda: datetime.now(timezone.utc), nullable=False)

    quotation = relationship("Quotation", back_populates="items")
    service = relationship("Service")
