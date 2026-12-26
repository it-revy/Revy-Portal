from sqlalchemy import event, inspect
from sqlalchemy.orm import Session

from app.audit.model import AuditLog
from app.core.exceptions import PermissionDeniedError
from app.crm.model import OpportunityQuotation
from app.crm.catalogue_model import OpportunityQuotationItem
from app.crm.invoice_model import ProformaInvoice, ProformaInvoiceRevision, ProformaInvoiceItem


_PI_MASTER_IMMUTABLE_ATTRS = (
    "id",
    "pi_number",
    "opportunity_id",
    "quotation_id",
    "account_id",
    "current_revision_number",
    "financial_year",
    "status",
    "lifecycle_origin",
    "issued_at",
    "created_by_id",
    "created_at",
)

_QUOTATION_DEACTIVATION_ALLOWED_ATTRS = frozenset({
    "status",
    "is_active",
    "deactivated_at",
    "deactivated_by_id",
    "deactivation_reason",
    "updated_at",
    "updated_by_id",
})


def _attr_changed(obj, attr: str) -> bool:
    hist = inspect(obj).attrs[attr].history
    return hist.has_changes()


def register_crm_orm_guards() -> None:
    """Register SQLAlchemy before_flush immutability listeners (parity with PG triggers)."""
    if getattr(register_crm_orm_guards, "_registered", False):
        return
    register_crm_orm_guards._registered = True

    @event.listens_for(Session, "before_flush")
    def _enforce_crm_and_audit_immutability(session: Session, flush_context, instances):
        # 1. Append-only AuditLog
        for obj in session.deleted:
            if isinstance(obj, AuditLog):
                raise PermissionDeniedError("Audit logs are append-only and cannot be deleted.")
            if isinstance(obj, (ProformaInvoice, ProformaInvoiceRevision, ProformaInvoiceItem)):
                raise PermissionDeniedError("Proforma invoices, revisions, and items are immutable and cannot be deleted.")
            if isinstance(obj, OpportunityQuotation):
                if getattr(obj, "status", "Draft") != "Draft":
                    raise PermissionDeniedError("Activated or Deactivated quotations cannot be deleted.")
            if isinstance(obj, OpportunityQuotationItem):
                q = obj.quotation or session.get(OpportunityQuotation, obj.quotation_id)
                if q and getattr(q, "status", "Draft") != "Draft":
                    raise PermissionDeniedError("Quotation items are immutable once quotation is Activated or Deactivated.")

        for obj in session.new:
            if isinstance(obj, OpportunityQuotationItem):
                q = obj.quotation or (session.get(OpportunityQuotation, obj.quotation_id) if obj.quotation_id else None)
                if q and getattr(q, "status", "Draft") != "Draft":
                    raise PermissionDeniedError("Cannot add items to a non-Draft quotation.")

        for obj in session.dirty:
            if not session.is_modified(obj, include_collections=False):
                continue

            if isinstance(obj, AuditLog):
                raise PermissionDeniedError("Audit logs are append-only and cannot be modified.")

            if isinstance(obj, (ProformaInvoiceRevision, ProformaInvoiceItem)):
                raise PermissionDeniedError("Proforma invoice revisions and line items are immutable.")

            if isinstance(obj, ProformaInvoice):
                if not session.info.get("allow_pi_deactivation"):
                    raise PermissionDeniedError("Proforma invoices cannot be modified directly.")
                for attr in _PI_MASTER_IMMUTABLE_ATTRS:
                    if _attr_changed(obj, attr):
                        raise PermissionDeniedError(f"Proforma invoice field '{attr}' is immutable.")
                is_active_hist = inspect(obj).attrs["is_active"].history
                if not (is_active_hist.deleted == [True] and is_active_hist.added == [False]):
                    raise PermissionDeniedError("Proforma invoice master update permitted only for active -> inactive deactivation.")

            if isinstance(obj, OpportunityQuotationItem):
                q = obj.quotation or session.get(OpportunityQuotation, obj.quotation_id)
                if q and getattr(q, "status", "Draft") != "Draft":
                    raise PermissionDeniedError("Quotation items cannot be modified once quotation is Activated or Deactivated.")

            if isinstance(obj, OpportunityQuotation):
                status_hist = inspect(obj).attrs["status"].history
                old_status = status_hist.deleted[0] if status_hist.deleted else obj.status
                new_status = obj.status

                if old_status == "Draft":
                    if new_status == "Activated" and not session.info.get("allow_quotation_activation"):
                        raise PermissionDeniedError("Direct quotation activation is prohibited; use activation service.")
                    continue

                if old_status == "Activated" and new_status == "Deactivated":
                    if not session.info.get("allow_quotation_deactivation"):
                        raise PermissionDeniedError("Direct quotation deactivation is prohibited; use deactivation service.")
                    for attr_state in inspect(obj).attrs:
                        if attr_state.key not in _QUOTATION_DEACTIVATION_ALLOWED_ATTRS and attr_state.history.has_changes():
                            if attr_state.key != "items":
                                raise PermissionDeniedError(
                                    f"Cannot modify '{attr_state.key}' during quotation deactivation."
                                )
                    continue

                raise PermissionDeniedError(f"Quotation in status '{old_status}' is immutable.")
