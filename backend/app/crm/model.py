import uuid
from datetime import datetime, timezone, date as py_date
from sqlalchemy import (
    Column,
    String,
    Boolean,
    DateTime,
    Date,
    ForeignKey,
    Text,
    Integer,
    Numeric,
    JSON,
    UniqueConstraint,
    CheckConstraint,
    Index,
    Table,
    text
)
from sqlalchemy.orm import relationship
from app.core.database import Base
from app.users.model import User


def generate_uuid():
    return str(uuid.uuid4())


class Account(Base):
    __tablename__ = "accounts"
    __table_args__ = (
        CheckConstraint("parent_account_id IS NULL OR parent_account_id <> id", name="ck_accounts_no_self_parent"),
        CheckConstraint(
            "address_reconciliation_status IN ('NOT_REVIEWED', 'PARTIALLY_RECONCILED', 'VERIFIED')",
            name="ck_accounts_addr_recon_status",
        ),
    )

    id = Column(String(36), primary_key=True, default=generate_uuid)
    account_id = Column(String(50), unique=True, index=True, nullable=False)
    customer_id = Column(String(100), nullable=True, index=True)
    name = Column(String(255), nullable=False, index=True)
    industry = Column(String(100), nullable=True)
    website = Column(String(255), nullable=True)
    phone = Column(String(50), nullable=True)
    email = Column(String(255), nullable=True)
    address = Column(Text, nullable=True)
    site_name = Column(String(255), nullable=True)
    business_area = Column(String(50), nullable=True)  # Biogas, WWT
    office_plot_number = Column(String(100), nullable=True)
    street_address = Column(String(255), nullable=True)
    country = Column(String(100), nullable=True)
    state = Column(String(100), nullable=True)
    city = Column(String(100), nullable=True)
    pin_code = Column(String(20), nullable=True, index=True)
    billing_office_plot_number = Column(String(100), nullable=True)
    billing_street_address = Column(String(255), nullable=True)
    billing_city = Column(String(100), nullable=True)
    billing_state = Column(String(100), nullable=True)
    billing_pin_code = Column(String(20), nullable=True)
    billing_country = Column(String(100), nullable=True)
    shipping_office_plot_number = Column(String(100), nullable=True)
    shipping_street_address = Column(String(255), nullable=True)
    shipping_city = Column(String(100), nullable=True)
    shipping_state = Column(String(100), nullable=True)
    shipping_pin_code = Column(String(20), nullable=True)
    shipping_country = Column(String(100), nullable=True)
    address_reconciliation_status = Column(String(30), nullable=False, default="NOT_REVIEWED", index=True)
    address_reconciliation_notes = Column(Text, nullable=True)
    address_reconciled_at = Column(DateTime, nullable=True)
    address_reconciled_by_id = Column(String(36), ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    billing_address = Column(Text, nullable=True)
    shipping_address = Column(Text, nullable=True)
    gst_number = Column(String(30), nullable=True)
    pan_number = Column(String(20), nullable=True)
    parent_account_id = Column(String(36), ForeignKey("accounts.id", ondelete="SET NULL"), nullable=True, index=True)
    currency_id = Column(String(36), ForeignKey("crm_currencies.id", ondelete="RESTRICT"), nullable=True, index=True)
    currency = Column(String(10), nullable=True)
    created_by_id = Column(String(36), ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    updated_by_id = Column(String(36), ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    is_active = Column(Boolean, default=True, nullable=False)
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))
    updated_at = Column(DateTime, default=lambda: datetime.now(timezone.utc), onupdate=lambda: datetime.now(timezone.utc))

    contacts = relationship("Contact", back_populates="account", cascade="all, delete-orphan")
    leads = relationship("Lead", back_populates="account")
    parent_account = relationship("Account", remote_side=[id], backref="sub_accounts")
    currency_rel = relationship("Currency", foreign_keys=[currency_id])
    created_by = relationship("User", foreign_keys=[created_by_id])
    updated_by = relationship("User", foreign_keys=[updated_by_id])
    address_reconciled_by = relationship("User", foreign_keys=[address_reconciled_by_id])


class Contact(Base):
    __tablename__ = "contacts"

    id = Column(String(36), primary_key=True, default=generate_uuid)
    contact_id = Column(String(50), unique=True, index=True, nullable=False)
    account_id = Column(String(36), ForeignKey("accounts.id", ondelete="SET NULL"), nullable=True, index=True)
    name = Column(String(255), nullable=False, index=True)
    email = Column(String(255), nullable=True, index=True)
    mobile_number = Column(String(50), nullable=True, index=True)
    designation = Column(String(100), nullable=True)
    first_name = Column(String(100), nullable=True)
    last_name = Column(String(100), nullable=True)
    whatsapp_number = Column(String(30), nullable=True)
    is_primary = Column(Boolean, default=False, nullable=False)
    created_by_id = Column(String(36), ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    updated_by_id = Column(String(36), ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    is_active = Column(Boolean, default=True, nullable=False)
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))
    updated_at = Column(DateTime, default=lambda: datetime.now(timezone.utc), onupdate=lambda: datetime.now(timezone.utc))

    account = relationship("Account", back_populates="contacts")
    leads = relationship("Lead", back_populates="contact")
    created_by = relationship("User", foreign_keys=[created_by_id])
    updated_by = relationship("User", foreign_keys=[updated_by_id])


class LeadRequirementType(Base):
    __tablename__ = "lead_requirement_types"

    id = Column(String(36), primary_key=True, default=generate_uuid)
    lead_id = Column(String(36), ForeignKey("leads.id", ondelete="CASCADE"), nullable=False, index=True)
    requirement_type = Column(String(50), nullable=False, index=True)  # "Consulting", "Sample Testing", "Product"
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))

    __table_args__ = (
        UniqueConstraint("lead_id", "requirement_type", name="uq_lead_requirement_type"),
    )

    lead = relationship("Lead", back_populates="requirement_types")


class LeadContactMethod(Base):
    __tablename__ = "lead_contact_methods"

    id = Column(String(36), primary_key=True, default=generate_uuid)
    lead_id = Column(String(36), ForeignKey("leads.id", ondelete="CASCADE"), nullable=False, index=True)
    contact_method = Column(String(50), nullable=False)  # "Email", "Phone", "WhatsApp", "Meeting"
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))

    __table_args__ = (
        UniqueConstraint("lead_id", "contact_method", name="uq_lead_contact_method"),
    )

    lead = relationship("Lead", back_populates="contact_methods")


# Normalized Association Table for Multiple Contacts on a Lead
lead_additional_contacts = Table(
    "lead_additional_contacts",
    Base.metadata,
    Column("lead_id", String(36), ForeignKey("leads.id", ondelete="CASCADE"), primary_key=True),
    Column("contact_id", String(36), ForeignKey("contacts.id", ondelete="CASCADE"), primary_key=True),
    Column("created_at", DateTime, default=lambda: datetime.now(timezone.utc)),
)


opportunity_additional_contacts = Table(
    "crm_opportunity_additional_contacts",
    Base.metadata,
    Column("opportunity_id", String(36), ForeignKey("crm_opportunities.id", ondelete="CASCADE"), primary_key=True),
    Column("contact_id", String(36), ForeignKey("contacts.id", ondelete="CASCADE"), primary_key=True),
    Column("created_at", DateTime, default=lambda: datetime.now(timezone.utc)),
)


class Opportunity(Base):
    __tablename__ = "crm_opportunities"
    __table_args__ = (
        CheckConstraint(
            "account_id IS NOT NULL OR contact_id IS NOT NULL",
            name="ck_crm_opportunities_account_or_contact"
        ),
        CheckConstraint(
            "estimated_value IS NULL OR estimated_value >= 0",
            name="ck_crm_opportunities_amount_non_negative"
        ),
        CheckConstraint(
            "stage IN ('Enquiry', 'Offer', 'Negotiation', 'PI Issued', 'Supply', 'Payment', 'Dormant')",
            name="ck_crm_opportunities_stage"
        ),
        CheckConstraint(
            "client_status IS NULL OR client_status IN ('New', 'Existing')",
            name="ck_crm_opportunities_client_status"
        ),
    )

    id = Column(String(36), primary_key=True, default=generate_uuid)
    opportunity_id = Column(String(50), unique=True, index=True, nullable=False)  # OPP-00001
    name = Column(String(255), nullable=False, index=True)
    account_id = Column(String(36), ForeignKey("accounts.id", ondelete="RESTRICT"), nullable=True, index=True)
    contact_id = Column(String(36), ForeignKey("contacts.id", ondelete="SET NULL"), nullable=True, index=True)
    originating_lead_id = Column(String(36), ForeignKey("leads.id", ondelete="SET NULL"), nullable=True, index=True)

    status = Column(String(50), nullable=False, default="Open", index=True)  # Open, Won, Lost
    stage = Column(String(50), nullable=False, default="Enquiry", index=True)  # Enquiry, Offer, Negotiation, PI Issued, Supply, Payment, Dormant
    client_status = Column(String(50), nullable=True)  # New (First time enquiry) or Existing; auto-determined from Account
    loss_reason = Column(Text, nullable=True)
    won_reason = Column(Text, nullable=True)
    closed_by_id = Column(String(36), ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    reopened_at = Column(DateTime, nullable=True)
    reopened_by_id = Column(String(36), ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    business_area = Column(String(50), nullable=True, default="Biogas")  # Biogas, WWT
    expected_close_date = Column(Date, nullable=True, index=True)
    actual_close_date = Column(DateTime, nullable=True)
    sub_status = Column(String(255), nullable=True)

    currency_id = Column(String(36), ForeignKey("crm_currencies.id", ondelete="RESTRICT"), nullable=True, index=True)
    currency = Column(String(10), nullable=False, default="INR")
    price_list_id = Column(String(36), ForeignKey("crm_price_lists.id", ondelete="SET NULL"), nullable=True, index=True)
    estimated_value = Column(Numeric(12, 2), nullable=True)
    description = Column(Text, nullable=True)
    requirement_summary = Column(Text, nullable=True)
    requirement_types = Column(Text, nullable=True)

    assigned_to_user_id = Column(String(36), ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True)
    created_by_id = Column(String(36), ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    updated_by_id = Column(String(36), ForeignKey("users.id", ondelete="SET NULL"), nullable=True)

    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc), index=True)
    updated_at = Column(DateTime, default=lambda: datetime.now(timezone.utc), onupdate=lambda: datetime.now(timezone.utc))

    account = relationship("Account", backref="opportunities")
    contact = relationship("Contact", backref="opportunities")
    additional_contacts = relationship(
        "Contact",
        secondary=opportunity_additional_contacts,
        backref="additional_opportunities",
        lazy="selectin",
    )
    currency_rel = relationship("Currency", foreign_keys=[currency_id])
    price_list = relationship("PriceList", foreign_keys=[price_list_id])
    originating_lead = relationship("Lead", foreign_keys=[originating_lead_id], backref="opportunities")
    assigned_to = relationship("User", foreign_keys=[assigned_to_user_id])
    created_by = relationship("User", foreign_keys=[created_by_id])
    updated_by = relationship("User", foreign_keys=[updated_by_id])
    closed_by = relationship("User", foreign_keys=[closed_by_id])
    reopened_by = relationship("User", foreign_keys=[reopened_by_id])

    consulting_engagements = relationship("ConsultingEngagement", back_populates="opportunity")
    sample_submissions = relationship("SampleSubmission", back_populates="opportunity")
    product_transactions = relationship("ProductTransaction", back_populates="opportunity")
    milestones = relationship("Milestone", back_populates="opportunity", cascade="all, delete-orphan")
    quotations = relationship("OpportunityQuotation", back_populates="opportunity", cascade="all, delete-orphan", order_by="desc(OpportunityQuotation.created_at)")
    communications = relationship("LeadCommunicationHistory", back_populates="opportunity", cascade="all, delete-orphan", order_by="desc(LeadCommunicationHistory.communication_date)")
    stage_history = relationship("OpportunityStageHistory", back_populates="opportunity", cascade="all, delete-orphan", order_by="desc(OpportunityStageHistory.created_at)")


class OpportunityStageHistory(Base):
    __tablename__ = "crm_opportunity_stage_history"

    id = Column(String(36), primary_key=True, default=generate_uuid)
    opportunity_id = Column(String(36), ForeignKey("crm_opportunities.id", ondelete="CASCADE"), nullable=False, index=True)
    previous_stage = Column(String(50), nullable=True)
    new_stage = Column(String(50), nullable=False, index=True)
    triggering_event = Column(String(100), nullable=False, index=True)
    triggering_user_id = Column(String(36), ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    triggering_user_name = Column(String(255), nullable=True)
    remarks = Column(Text, nullable=True)
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc), nullable=False, index=True)

    opportunity = relationship("Opportunity", back_populates="stage_history")
    triggering_user = relationship("User", foreign_keys=[triggering_user_id])


class Lead(Base):
    __tablename__ = "leads"

    id = Column(String(36), primary_key=True, default=generate_uuid)
    lead_id = Column(String(50), unique=True, index=True, nullable=False)
    lead_name = Column(String(255), nullable=True, index=True)  # Topic / Lead Name (Optional)

    # Section 1 - Lead-owned Contact Information
    contact_person_name = Column(String(200), nullable=True)
    first_name = Column(String(100), nullable=True)
    last_name = Column(String(100), nullable=True)
    job_title = Column(String(100), nullable=True)  # Designation
    business_phone = Column(String(50), nullable=True)  # Company Phone
    mobile_phone = Column(String(50), nullable=True)
    alternate_mobile = Column(String(50), nullable=True)
    contact_email = Column(String(255), nullable=True, index=True)

    # Section 2 - Lead-owned Company Information
    company_name = Column(String(255), nullable=True, index=True)
    company_email = Column(String(255), nullable=True)
    website_link = Column(String(255), nullable=True)  # Company website
    location = Column(String(255), nullable=True)  # Address / Client Location
    city = Column(String(100), nullable=True)
    state = Column(String(100), nullable=True)
    country = Column(String(100), nullable=True)
    postal_code = Column(String(30), nullable=True)
    site_name = Column(String(255), nullable=True)
    communication_channel = Column(String(50), nullable=True, default="Email")
    connected_date = Column(Date, nullable=True, index=True)  # Client connection date

    # Section 3 - Additional Lead Information
    lead_source = Column(String(50), nullable=False, default="Website")  # Canonical 12 options
    rating = Column(String(50), nullable=True)  # Hot, Warm, Cold

    # Section 4 - Description & Business Information
    description = Column(Text, nullable=True)
    industry = Column(String(100), nullable=True)
    number_of_employees = Column(Integer, nullable=True)
    currency_id = Column(String(36), ForeignKey("crm_currencies.id", ondelete="RESTRICT"), nullable=True, index=True)
    currency = Column(String(10), nullable=False, default="INR")
    business_area = Column(String(50), nullable=False, default="Biogas")  # "Biogas", "WWT"
    requirement_type = Column(String(50), nullable=True)  # Preserved for backward-compatibility
    requirement_summary = Column(Text, nullable=True)
    requested_product_service = Column(String(255), nullable=True, index=True)
    normalized_requirement = Column(String(255), nullable=True)

    # Section 5 - Preferred Contact Method
    preferred_contact_method = Column(String(50), nullable=True)

    # Foreign key relationships (optional at creation time)
    account_id = Column(String(36), ForeignKey("accounts.id", ondelete="SET NULL"), nullable=True, index=True)
    contact_id = Column(String(36), ForeignKey("contacts.id", ondelete="SET NULL"), nullable=True, index=True)  # Primary Contact (Optional)
    assigned_to_user_id = Column(String(36), ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True)  # Lead Owner

    # Lead Lifecycle Status (New, Contacted, In Discussion, Dormant, Disqualified)
    lifecycle_status = Column(String(50), nullable=False, default="New", index=True)
    legacy_lifecycle_status = Column(String(50), nullable=True)
    remarks = Column(Text, nullable=True)
    disqualification_reason = Column(Text, nullable=True)

    # Lead Qualification & Conversion Links
    opportunity_id = Column(String(36), ForeignKey("crm_opportunities.id", ondelete="SET NULL"), nullable=True, index=True)
    qualified_at = Column(DateTime, nullable=True)
    qualified_by_id = Column(String(36), ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    converted_at = Column(DateTime, nullable=True)
    converted_by_id = Column(String(36), ForeignKey("users.id", ondelete="SET NULL"), nullable=True)

    next_follow_up_date = Column(Date, nullable=True, index=True)
    next_follow_up_action = Column(Text, nullable=True)
    last_connected_date = Column(DateTime, nullable=True)

    created_by_id = Column(String(36), ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    updated_by_id = Column(String(36), ForeignKey("users.id", ondelete="SET NULL"), nullable=True)

    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc), index=True)
    updated_at = Column(DateTime, default=lambda: datetime.now(timezone.utc), onupdate=lambda: datetime.now(timezone.utc))

    __table_args__ = (
        CheckConstraint(
            "lifecycle_status IN ('New', 'Contacted', 'In Discussion', 'Qualified', 'Dormant', 'Disqualified', 'Open')",
            name="ck_leads_lifecycle_status"
        ),
        Index("ix_leads_lifecycle_followup", "lifecycle_status", "next_follow_up_date"),
        Index("ix_leads_account_product", "account_id", "requested_product_service"),
        Index("ix_leads_contact_product", "contact_id", "requested_product_service"),
        Index("ix_leads_normalized_requirement", "normalized_requirement"),
    )

    account = relationship("Account", back_populates="leads")
    contact = relationship("Contact", back_populates="leads")  # Primary Contact
    currency_rel = relationship("Currency", foreign_keys=[currency_id])
    additional_contacts = relationship(
        "Contact",
        secondary=lead_additional_contacts,
        backref="additional_leads",
        lazy="selectin"
    )
    assigned_to = relationship("User", foreign_keys=[assigned_to_user_id])
    created_by = relationship("User", foreign_keys=[created_by_id])
    updated_by = relationship("User", foreign_keys=[updated_by_id])
    qualified_by = relationship("User", foreign_keys=[qualified_by_id])
    converted_by = relationship("User", foreign_keys=[converted_by_id])
    opportunity = relationship("Opportunity", foreign_keys=[opportunity_id], backref="originating_lead_ref")
    requirement_types = relationship(
        "LeadRequirementType",
        back_populates="lead",
        cascade="all, delete-orphan",
        order_by="LeadRequirementType.created_at"
    )
    contact_methods = relationship(
        "LeadContactMethod",
        back_populates="lead",
        cascade="all, delete-orphan",
        order_by="LeadContactMethod.created_at"
    )
    communications = relationship(
        "LeadCommunicationHistory",
        back_populates="lead",
        cascade="all, delete-orphan",
        order_by="desc(LeadCommunicationHistory.communication_date)"
    )
    nurturing_process = relationship(
        "LeadNurturingProcess",
        back_populates="lead",
        uselist=False,
        cascade="all, delete-orphan"
    )
    nurturing_activities = relationship(
        "NurturingActivity",
        back_populates="lead",
        cascade="all, delete-orphan",
        order_by="NurturingActivity.stage_number"
    )


class LeadCommunicationHistory(Base):
    __tablename__ = "lead_communications"

    id = Column(String(36), primary_key=True, default=generate_uuid)
    communication_id = Column(String(50), unique=True, index=True, nullable=False)
    lead_id = Column(String(36), ForeignKey("leads.id", ondelete="CASCADE"), nullable=True, index=True)
    opportunity_id = Column(String(36), ForeignKey("crm_opportunities.id", ondelete="CASCADE"), nullable=True, index=True)
    communication_date = Column(DateTime, nullable=False, default=lambda: datetime.now(timezone.utc), index=True)
    channel = Column(String(50), nullable=False)  # Email, Mobile/Call, WhatsApp, Teams, Other
    event_type = Column(String(100), nullable=False)  # Introductory mail sent, Introductory call, etc.
    summary = Column(Text, nullable=True)
    outcome = Column(Text, nullable=True)
    next_action = Column(Text, nullable=True)
    follow_up_date = Column(Date, nullable=True)

    # Unified Timeline & Nurturing Integration Fields
    subject = Column(String(255), nullable=True)
    interaction_source = Column(String(50), nullable=False, default="Manual")  # Manual, Lead Nurturing, Customer Response, Lead Status Change, System Event
    nurturing_activity_id = Column(String(36), ForeignKey("crm_nurturing_activities.id", ondelete="SET NULL"), nullable=True, unique=True, index=True)
    updated_at = Column(DateTime, default=lambda: datetime.now(timezone.utc), onupdate=lambda: datetime.now(timezone.utc))

    created_by_id = Column(String(36), ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))

    lead = relationship("Lead", back_populates="communications")
    opportunity = relationship("Opportunity", back_populates="communications")
    created_by = relationship("User", foreign_keys=[created_by_id])
    nurturing_activity = relationship("NurturingActivity", back_populates="interaction")

    @property
    def interaction_type(self):
        return self.channel

    @property
    def description(self):
        return self.summary

    @property
    def interaction_at(self):
        return self.communication_date


class LeadNurturingProcess(Base):
    __tablename__ = "crm_lead_nurturing"
    __table_args__ = (
        UniqueConstraint("lead_id", name="uq_crm_lead_nurturing_lead_id"),
    )

    id = Column(String(36), primary_key=True, default=generate_uuid)
    nurturing_id = Column(String(50), unique=True, index=True, nullable=False)  # NUR-00001
    lead_id = Column(String(36), ForeignKey("leads.id", ondelete="CASCADE"), nullable=False, unique=True, index=True)
    assigned_to_user_id = Column(String(36), ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True)
    current_stage = Column(Integer, nullable=False, default=1)
    nurturing_status = Column(String(50), nullable=False, default="Active", index=True)  # Active, Paused, Completed, Cancelled
    started_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))
    next_activity_date = Column(Date, nullable=True, index=True)
    next_activity_id = Column(String(36), nullable=True)
    last_activity_at = Column(DateTime, nullable=True)
    paused_at = Column(DateTime, nullable=True)
    pause_reason = Column(Text, nullable=True)
    stopped_at = Column(DateTime, nullable=True)
    stop_reason = Column(Text, nullable=True)
    completed_at = Column(DateTime, nullable=True)
    restart_count = Column(Integer, nullable=False, default=0)
    review_outcome = Column(String(50), nullable=True)
    review_notes = Column(Text, nullable=True)
    created_by_id = Column(String(36), ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    updated_by_id = Column(String(36), ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc), index=True)
    updated_at = Column(DateTime, default=lambda: datetime.now(timezone.utc), onupdate=lambda: datetime.now(timezone.utc))

    lead = relationship("Lead", back_populates="nurturing_process")
    assigned_to = relationship("User", foreign_keys=[assigned_to_user_id])
    created_by = relationship("User", foreign_keys=[created_by_id])
    updated_by = relationship("User", foreign_keys=[updated_by_id])
    activities = relationship(
        "NurturingActivity",
        back_populates="nurturing_process",
        cascade="all, delete-orphan",
        order_by="NurturingActivity.stage_number"
    )

    @property
    def process_status(self):
        return self.nurturing_status

    @process_status.setter
    def process_status(self, val):
        self.nurturing_status = val

    @property
    def current_stage_order(self):
        return self.current_stage


class NurturingActivity(Base):
    __tablename__ = "crm_nurturing_activities"

    id = Column(String(36), primary_key=True, default=generate_uuid)
    activity_id = Column(String(50), unique=True, index=True, nullable=False)  # ACT-00001
    nurturing_id = Column(String(36), ForeignKey("crm_lead_nurturing.id", ondelete="CASCADE"), nullable=False, index=True)
    lead_id = Column(String(36), ForeignKey("leads.id", ondelete="CASCADE"), nullable=False, index=True)
    stage_number = Column(Integer, nullable=False, index=True)
    activity_type = Column(String(50), nullable=False)  # Email, Phone Call, Meeting, Review, Waiting Period, Note, Other
    subject = Column(String(255), nullable=False)
    description = Column(Text, nullable=True)
    scheduled_at = Column(DateTime, nullable=False)
    due_date = Column(Date, nullable=False, index=True)
    started_at = Column(DateTime, nullable=True)
    completed_at = Column(DateTime, nullable=True, index=True)
    activity_status = Column(String(50), nullable=False, default="Pending", index=True)  # Pending, In Progress, Completed, Overdue, Skipped, Cancelled
    outcome = Column(String(100), nullable=True)
    notes = Column(Text, nullable=True)
    recipient = Column(String(255), nullable=True)
    email_message_reference = Column(String(255), nullable=True)
    skip_reason = Column(Text, nullable=True)
    reschedule_reason = Column(Text, nullable=True)
    callback_requested = Column(Boolean, default=False, nullable=False)
    callback_date = Column(Date, nullable=True)
    meeting_datetime = Column(DateTime, nullable=True)
    customer_response_date = Column(DateTime, nullable=True)
    customer_response_channel = Column(String(50), nullable=True)
    customer_response_notes = Column(Text, nullable=True)
    created_by_id = Column(String(36), ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    completed_by_id = Column(String(36), ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc), index=True)
    updated_at = Column(DateTime, default=lambda: datetime.now(timezone.utc), onupdate=lambda: datetime.now(timezone.utc))

    nurturing_process = relationship("LeadNurturingProcess", back_populates="activities")
    lead = relationship("Lead", back_populates="nurturing_activities")
    created_by = relationship("User", foreign_keys=[created_by_id])
    completed_by = relationship("User", foreign_keys=[completed_by_id])
    interaction = relationship("LeadCommunicationHistory", back_populates="nurturing_activity", uselist=False)

    @property
    def stage_order(self):
        return self.stage_number

    @property
    def activity_title(self):
        return self.subject

    @property
    def due_at(self):
        return self.due_date

    @property
    def completion_notes(self):
        return self.notes


class CrmSequence(Base):
    __tablename__ = "crm_sequences"

    id = Column(String(36), primary_key=True, default=generate_uuid)
    entity_name = Column(String(50), unique=True, nullable=False, index=True)  # "LEAD", "ACCOUNT", "CONTACT", "COMMUNICATION", "ENGAGEMENT", "SAMPLE", "TEST", "CHARGE", "PRODUCT_TX"
    current_value = Column(Integer, nullable=False, default=0)
    updated_at = Column(DateTime, default=lambda: datetime.now(timezone.utc), onupdate=lambda: datetime.now(timezone.utc))


# =========================================================================
# CHARGE-READY BUSINESS MODELS (PHASE 1 SPECIFICATION - SECTIONS 8 & 9)
# =========================================================================

class ConsultingEngagement(Base):
    __tablename__ = "crm_consulting_engagements"

    id = Column(String(36), primary_key=True, default=generate_uuid)
    engagement_id = Column(String(50), unique=True, index=True, nullable=False)  # ENG-00001
    account_id = Column(String(36), ForeignKey("accounts.id", ondelete="CASCADE"), nullable=False, index=True)
    contact_id = Column(String(36), ForeignKey("contacts.id", ondelete="SET NULL"), nullable=True, index=True)
    lead_id = Column(String(36), ForeignKey("leads.id", ondelete="SET NULL"), nullable=True, index=True)
    opportunity_id = Column(String(36), ForeignKey("crm_opportunities.id", ondelete="SET NULL"), nullable=True, index=True)

    title = Column(String(255), nullable=False, default="Consulting Engagement")
    scope_description = Column(Text, nullable=True)
    contract_start_date = Column(Date, nullable=True)
    contract_end_date = Column(Date, nullable=True)
    duration_months = Column(Integer, nullable=True)
    agreed_fee = Column(Numeric(12, 2), nullable=False, default=0.0)
    billing_arrangement = Column(String(100), nullable=True)  # Monthly, Milestone-based, Lump Sum, Configurable
    status = Column(String(50), nullable=False, default="Draft")  # Draft, Active, Completed, Terminated, Renewed
    renewal_history = Column(Text, nullable=True)

    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))
    updated_at = Column(DateTime, default=lambda: datetime.now(timezone.utc), onupdate=lambda: datetime.now(timezone.utc))

    account = relationship("Account", backref="consulting_engagements")
    contact = relationship("Contact", backref="consulting_engagements")
    lead = relationship("Lead", backref="consulting_engagements")
    opportunity = relationship("Opportunity", back_populates="consulting_engagements")

    @property
    def duration_description(self):
        return self.scope_description or (f"{self.duration_months} months" if self.duration_months else None)

    @duration_description.setter
    def duration_description(self, val):
        self.scope_description = val

    @property
    def notes(self):
        return self.renewal_history

    @notes.setter
    def notes(self, val):
        self.renewal_history = val


class SampleSubmission(Base):
    __tablename__ = "crm_sample_submissions"

    id = Column(String(36), primary_key=True, default=generate_uuid)
    sample_id = Column(String(50), unique=True, index=True, nullable=False)  # SMP-00001
    lead_id = Column(String(36), ForeignKey("leads.id", ondelete="SET NULL"), nullable=True, index=True)
    account_id = Column(String(36), ForeignKey("accounts.id", ondelete="CASCADE"), nullable=False, index=True)
    contact_id = Column(String(36), ForeignKey("contacts.id", ondelete="SET NULL"), nullable=True, index=True)
    opportunity_id = Column(String(36), ForeignKey("crm_opportunities.id", ondelete="SET NULL"), nullable=True, index=True)

    sample_description = Column(String(255), nullable=False)
    sample_type = Column(String(100), nullable=True)
    receipt_date = Column(Date, nullable=True)
    condition_on_receipt = Column(String(255), nullable=True)
    status = Column(String(50), nullable=False, default="Received")  # Received, In-Testing, Completed, Failed, Contaminated, Spoiled, Unsuitable, Cancelled
    sample_level_charge = Column(Numeric(12, 2), nullable=False, default=0.0)

    # Operational failure / unsuitability handling (Section 9)
    is_unsuitable = Column(Boolean, default=False, nullable=False)
    failure_reason = Column(String(255), nullable=True)  # Incorrect sample, Contaminated, Spoiled/expired, Insufficient, Stopped midway, Other
    stage_reached = Column(String(100), nullable=True)
    work_performed = Column(Text, nullable=True)
    charge_decision = Column(String(50), nullable=True)  # Full Charge Authorized, Partial Charge, Waived
    authorized_charge_amount = Column(Numeric(12, 2), nullable=True)
    notes = Column(Text, nullable=True)

    # Replacement / retest sample reference
    replacement_of_sample_id = Column(String(36), ForeignKey("crm_sample_submissions.id", ondelete="SET NULL"), nullable=True, index=True)

    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))
    updated_at = Column(DateTime, default=lambda: datetime.now(timezone.utc), onupdate=lambda: datetime.now(timezone.utc))

    account = relationship("Account", backref="sample_submissions")
    contact = relationship("Contact", backref="sample_submissions")
    lead = relationship("Lead", backref="sample_submissions")
    opportunity = relationship("Opportunity", back_populates="sample_submissions")
    replacement_of = relationship("SampleSubmission", remote_side=[id], backref="replacements")
    tests = relationship("SampleTestRequest", back_populates="sample", cascade="all, delete-orphan")
    charges = relationship("TestingChargeRecord", back_populates="sample", cascade="all, delete-orphan")

    @property
    def sample_status(self):
        return self.status

    @property
    def sample_charge(self):
        return self.sample_level_charge

    @property
    def chargeable_amount(self):
        return self.authorized_charge_amount

    @property
    def replacement_for_sample_id(self):
        return self.replacement_of_sample_id

    @property
    def requested_tests(self):
        return self.tests


class SampleTestRequest(Base):
    __tablename__ = "crm_sample_tests"

    id = Column(String(36), primary_key=True, default=generate_uuid)
    test_record_id = Column(String(50), unique=True, index=True, nullable=False)  # TST-00001
    sample_id = Column(String(36), ForeignKey("crm_sample_submissions.id", ondelete="CASCADE"), nullable=False, index=True)
    test_name = Column(String(255), nullable=False)
    test_type = Column(String(100), nullable=True)
    status = Column(String(50), nullable=False, default="Pending")  # Pending, In-Progress, Completed, Cancelled
    unit_price = Column(Numeric(12, 2), nullable=False, default=0.0)
    quantity = Column(Numeric(10, 2), nullable=False, default=1.0)
    test_result_reference = Column(String(255), nullable=True)
    notes = Column(Text, nullable=True)

    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))
    updated_at = Column(DateTime, default=lambda: datetime.now(timezone.utc), onupdate=lambda: datetime.now(timezone.utc))

    sample = relationship("SampleSubmission", back_populates="tests")

    @property
    def test_rate(self):
        return self.unit_price

    @property
    def billable_units(self):
        return self.quantity


class TestingChargeRecord(Base):
    __tablename__ = "crm_testing_charges"
    __test__ = False

    id = Column(String(36), primary_key=True, default=generate_uuid)
    charge_id = Column(String(50), unique=True, index=True, nullable=False)  # CHG-00001
    sample_id = Column(String(36), ForeignKey("crm_sample_submissions.id", ondelete="CASCADE"), nullable=False, index=True)
    lead_id = Column(String(36), ForeignKey("leads.id", ondelete="SET NULL"), nullable=True, index=True)
    account_id = Column(String(36), ForeignKey("accounts.id", ondelete="CASCADE"), nullable=False, index=True)

    charge_type = Column(String(50), nullable=False, default="TEST_CHARGE")
    charge_description = Column(String(255), nullable=True)
    charge_amount = Column(Numeric(12, 2), nullable=False, default=0.0)
    agreed_unit_rate = Column(Numeric(12, 2), nullable=True)
    billable_units = Column(Numeric(10, 2), nullable=True, default=1.0)

    sample_charge_applied = Column(Numeric(12, 2), nullable=False, default=0.0)
    tests_total = Column(Numeric(12, 2), nullable=False, default=0.0)
    approved_additional_charges = Column(Numeric(12, 2), nullable=False, default=0.0)
    applicable_discounts = Column(Numeric(12, 2), nullable=False, default=0.0)
    final_calculated_total = Column(Numeric(12, 2), nullable=False, default=0.0)

    currency = Column(String(10), nullable=False, default="INR")
    billing_status = Column(String(50), nullable=False, default="Pending")  # Pending, Billed, Waived, Invoiced
    idempotency_key = Column(String(100), unique=True, nullable=True, index=True)
    notes = Column(Text, nullable=True)

    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))
    updated_at = Column(DateTime, default=lambda: datetime.now(timezone.utc), onupdate=lambda: datetime.now(timezone.utc))

    sample = relationship("SampleSubmission", back_populates="charges")
    lead = relationship("Lead", backref="testing_charges")
    account = relationship("Account", backref="testing_charges")


class ProductTransaction(Base):
    __tablename__ = "crm_product_transactions"

    id = Column(String(36), primary_key=True, default=generate_uuid)
    transaction_id = Column(String(50), unique=True, index=True, nullable=False)  # PRD-00001
    lead_id = Column(String(36), ForeignKey("leads.id", ondelete="SET NULL"), nullable=True, index=True)
    account_id = Column(String(36), ForeignKey("accounts.id", ondelete="CASCADE"), nullable=False, index=True)
    contact_id = Column(String(36), ForeignKey("contacts.id", ondelete="SET NULL"), nullable=True, index=True)
    opportunity_id = Column(String(36), ForeignKey("crm_opportunities.id", ondelete="SET NULL"), nullable=True, index=True)

    product_name = Column(String(255), nullable=False)
    sku_code = Column(String(100), nullable=True)
    transaction_type = Column(String(50), nullable=False, default="Recommendation")  # Recommendation, Quotation, Customer Commitment, Confirmed Order
    status = Column(String(50), nullable=False, default="Pending")  # Pending, Accepted, Invoiced, Cancelled
    quantity = Column(Numeric(10, 2), nullable=False, default=1.0)
    unit_of_measure = Column(String(50), nullable=False, default="litres")  # litres, kilograms, units, metric tons
    unit_rate = Column(Numeric(12, 2), nullable=False, default=0.0)
    discount_amount = Column(Numeric(12, 2), nullable=False, default=0.0)
    calculated_amount = Column(Numeric(12, 2), nullable=False, default=0.0)
    currency = Column(String(10), nullable=False, default="INR")
    notes = Column(Text, nullable=True)

    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))
    updated_at = Column(DateTime, default=lambda: datetime.now(timezone.utc), onupdate=lambda: datetime.now(timezone.utc))

    lead = relationship("Lead", backref="product_transactions")
    account = relationship("Account", backref="product_transactions")
    contact = relationship("Contact", backref="product_transactions")
    opportunity = relationship("Opportunity", back_populates="product_transactions")

    @property
    def product_reference(self):
        return self.product_name

    @product_reference.setter
    def product_reference(self, value):
        self.product_name = value


class Milestone(Base):
    __tablename__ = "crm_milestones"

    id = Column(String(36), primary_key=True, default=generate_uuid)
    milestone_id = Column(String(50), unique=True, index=True, nullable=False)  # MLS-00001
    opportunity_id = Column(String(36), ForeignKey("crm_opportunities.id", ondelete="CASCADE"), nullable=False, index=True)
    workstream_type = Column(String(50), nullable=True)  # "consulting", "sample_testing", "product", "general"
    workstream_id = Column(String(36), nullable=True)
    title = Column(String(255), nullable=False)
    description = Column(Text, nullable=True)
    planned_start_date = Column(Date, nullable=True)
    due_date = Column(Date, nullable=True, index=True)
    status = Column(String(50), nullable=False, default="Pending", index=True)  # Pending, In Progress, Completed, Cancelled
    completed_at = Column(DateTime, nullable=True)
    completion_notes = Column(Text, nullable=True)

    assigned_to_user_id = Column(String(36), ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True)
    created_by_id = Column(String(36), ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    updated_by_id = Column(String(36), ForeignKey("users.id", ondelete="SET NULL"), nullable=True)

    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc), index=True)
    updated_at = Column(DateTime, default=lambda: datetime.now(timezone.utc), onupdate=lambda: datetime.now(timezone.utc))

    opportunity = relationship("Opportunity", back_populates="milestones")
    assigned_to = relationship("User", foreign_keys=[assigned_to_user_id])
    created_by = relationship("User", foreign_keys=[created_by_id])
    updated_by = relationship("User", foreign_keys=[updated_by_id])


class OpportunityQuotation(Base):
    __tablename__ = "crm_opportunity_quotations"
    __table_args__ = (
        UniqueConstraint("quotation_number", "revision_number", name="uq_crm_opportunity_quotations_num_rev"),
        UniqueConstraint("opportunity_id", "revision_number", name="uq_crm_opp_quotations_opp_rev"),
        CheckConstraint("selected_address_type IN ('BILLING', 'SHIPPING')", name="ck_opp_quote_addr_type"),
        CheckConstraint(
            "kind_attention_title IS NULL OR kind_attention_title IN ('Dr.', 'Mr.', 'Mrs.', 'Miss.')",
            name="ck_opp_quote_kind_attn_title",
        ),
        CheckConstraint("status IN ('Draft', 'Activated', 'Deactivated')", name="ck_opp_quote_status_valid"),
        CheckConstraint(
            "(status = 'Activated' AND is_active = true) OR (status <> 'Activated' AND is_active = false)",
            name="ck_opp_quote_active_consistency",
        ),
        Index(
            "uq_crm_opp_one_active_quotation",
            "opportunity_id",
            unique=True,
            postgresql_where=text("is_active = true"),
            sqlite_where=text("is_active = 1"),
        ),
        Index(
            "uq_opp_quote_activation_idem",
            "activation_idempotency_key",
            unique=True,
            postgresql_where=text("activation_idempotency_key IS NOT NULL"),
            sqlite_where=text("activation_idempotency_key IS NOT NULL"),
        ),
    )

    id = Column(String(36), primary_key=True, default=generate_uuid)
    quotation_number = Column(String(50), index=True, nullable=False)  # QT-00001
    opportunity_id = Column(String(36), ForeignKey("crm_opportunities.id", ondelete="CASCADE"), nullable=False, index=True)
    revision_number = Column(Integer, nullable=False, default=1)
    version = Column(String(10), nullable=False, default="V1")
    parent_version_id = Column(String(36), ForeignKey("crm_opportunity_quotations.id", ondelete="SET NULL"), nullable=True, index=True)
    is_active = Column(Boolean, nullable=False, default=False, index=True)

    title = Column(String(255), nullable=True)
    reference_name = Column(String(255), nullable=True)
    status = Column(String(50), nullable=False, default="Draft", index=True)
    # Statuses: Draft, Activated, Deactivated

    selected_address_type = Column(String(20), nullable=False, default="BILLING")
    address_snapshot = Column(JSON(none_as_null=True), nullable=True)
    kind_attention_title = Column(String(10), nullable=True)
    kind_attention_name = Column(String(255), nullable=True)

    amount = Column(Numeric(12, 2), nullable=False, default=0.0)
    subtotal = Column(Numeric(14, 2), nullable=False, default=0.0)
    tax_type = Column(String(50), nullable=True, default="INTRA_STATE")
    tax_configuration_id = Column(String(36), ForeignKey("crm_tax_configurations.id", ondelete="SET NULL"), nullable=True)
    cgst_amount = Column(Numeric(14, 2), nullable=False, default=0.0)
    sgst_amount = Column(Numeric(14, 2), nullable=False, default=0.0)
    igst_amount = Column(Numeric(14, 2), nullable=False, default=0.0)
    total_tax = Column(Numeric(14, 2), nullable=False, default=0.0)
    discount_amount = Column(Numeric(14, 2), nullable=False, default=0.0)
    currency = Column(String(10), nullable=False, default="INR")
    quotation_date = Column(Date, nullable=False, default=lambda: py_date.today())
    valid_until_date = Column(Date, nullable=True)

    terms_and_conditions = Column(Text, nullable=True)
    notes = Column(Text, nullable=True)
    rejection_reason = Column(Text, nullable=True)

    file_id = Column(String(100), nullable=True, index=True)
    document_name = Column(String(255), nullable=True)

    approved_by_id = Column(String(36), ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    approved_at = Column(DateTime, nullable=True)

    activated_at = Column(DateTime, nullable=True)
    activated_by_id = Column(String(36), ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    deactivated_at = Column(DateTime, nullable=True)
    deactivated_by_id = Column(String(36), ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    deactivation_reason = Column(Text, nullable=True)
    activation_idempotency_key = Column(String(100), nullable=True)

    sent_method = Column(String(50), nullable=True)
    sent_to = Column(String(255), nullable=True)
    sent_at = Column(DateTime, nullable=True)
    sent_by_id = Column(String(36), ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    sending_evidence = Column(Text, nullable=True)

    created_by_id = Column(String(36), ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    updated_by_id = Column(String(36), ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc), index=True)
    updated_at = Column(DateTime, default=lambda: datetime.now(timezone.utc), onupdate=lambda: datetime.now(timezone.utc))

    opportunity = relationship("Opportunity", back_populates="quotations")
    parent_version = relationship("OpportunityQuotation", remote_side=[id])
    approved_by = relationship("User", foreign_keys=[approved_by_id])
    activated_by = relationship("User", foreign_keys=[activated_by_id])
    deactivated_by = relationship("User", foreign_keys=[deactivated_by_id])
    sent_by = relationship("User", foreign_keys=[sent_by_id])
    created_by = relationship("User", foreign_keys=[created_by_id])
    updated_by = relationship("User", foreign_keys=[updated_by_id])


class CrmIdempotencyRecord(Base):
    __tablename__ = "crm_idempotency_records"
    __table_args__ = (
        UniqueConstraint("user_id", "client_request_id", name="uq_crm_idempotency_user_request"),
        Index("ix_crm_idempotency_user_req", "user_id", "client_request_id"),
    )

    id = Column(String(36), primary_key=True, default=generate_uuid)
    user_id = Column(String(36), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    client_request_id = Column(String(100), nullable=False, index=True)
    lead_id = Column(String(36), ForeignKey("leads.id", ondelete="SET NULL"), nullable=True, index=True)
    status = Column(String(20), nullable=False, default="PROCESSING")  # PROCESSING, COMPLETED, FAILED
    response_code = Column(Integer, nullable=True, default=201)
    error_message = Column(Text, nullable=True)
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc), index=True)
    updated_at = Column(DateTime, default=lambda: datetime.now(timezone.utc), onupdate=lambda: datetime.now(timezone.utc))

    user = relationship("User", foreign_keys=[user_id])
    lead = relationship("Lead", foreign_keys=[lead_id])


# =========================================================================
# PRODUCT & SERVICE CATALOGUE MANAGEMENT MODELS
# =========================================================================
from app.crm.catalogue_model import (
    ServiceCategory,
    BillingUnit,
    ReportingUnit,
    SampleType,
    TestingMethod,
    Currency,
    TaxConfiguration,
    TaxRate,
    Service,
    ServiceSampleType,
    ServiceTestingMethod,
    ServiceReportingParameter,
    ServicePriceHistory,
    Package,
    PackageVersion,
    PackageComponent,
    PackageAddOnConfiguration,
    OpportunityQuotationItem
)

from app.crm.invoice_model import (
    CrmCompanySettings,
    ProformaInvoice,
    ProformaInvoiceRevision,
    ProformaInvoiceItem
)


