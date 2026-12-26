import logging
import uuid
from datetime import datetime, date as py_date, timezone
from decimal import Decimal
from typing import Any, Dict, List, Optional, Tuple

from fastapi import Request
from sqlalchemy import func, or_, text
from sqlalchemy.orm import Session, joinedload

from app.audit.service import AuditService
from app.core.dependencies import CurrentUser
from app.core.exceptions import AppException, NotFoundError, PermissionDeniedError, ValidationError
from app.crm.catalogue_model import OpportunityQuotationItem, Service
from app.crm.financial_service import FinancialCalculator, get_currency_symbol, money
from app.crm.invoice_model import ProformaInvoice, ProformaInvoiceItem, ProformaInvoiceRevision
from app.crm.invoice_service import ProformaInvoiceService, get_financial_year
from app.crm.model import Account, Opportunity, OpportunityQuotation
from app.crm.permissions import is_crm_admin_only, is_crm_commercial_writer
from app.crm.schema import APPROVED_CURRENCIES, CommercialQuotationDraftRequest, QuotationActivateRequest
from app.crm.service import get_next_sequence_id, record_opportunity_stage_transition

logger = logging.getLogger("revy.crm.commercial")


def _clean(val: Optional[str]) -> Optional[str]:
    if val is None:
        return None
    s = val.strip()
    return s if s else None


class CommercialLifecycleService:
    """
    Phase 3 Commercial Workspace, Quotation Version Lineage, Atomic Activation,
    Deactivation, and PI Snapshot Lifecycle Service (P3-DEC-01..07, UQ-01..03).
    """

    def __init__(self, db: Session):
        self.db = db
        self.audit_service = AuditService(db)

    def _is_pg(self) -> bool:
        return self.db.bind is not None and self.db.bind.dialect.name == "postgresql"

    def _get_opportunity_or_404(self, opp_id: str, for_update: bool = False) -> Opportunity:
        q = self.db.query(Opportunity).options(joinedload(Opportunity.account)).filter(
            or_(Opportunity.id == opp_id, Opportunity.opportunity_id == opp_id)
        )
        if for_update and self._is_pg():
            q = q.with_for_update(of=Opportunity)
        opp = q.first()
        if not opp:
            raise NotFoundError(f"Opportunity '{opp_id}' not found.")
        return opp

    def _get_quotation_or_404(self, quotation_id: str, for_update: bool = False) -> OpportunityQuotation:
        q = self.db.query(OpportunityQuotation).options(
            joinedload(OpportunityQuotation.opportunity).joinedload(Opportunity.account),
            joinedload(OpportunityQuotation.items),
        ).filter(
            or_(OpportunityQuotation.id == quotation_id, OpportunityQuotation.quotation_number == quotation_id)
        )
        if for_update and self._is_pg():
            q = q.with_for_update(of=OpportunityQuotation)
        quote = q.first()
        if not quote:
            raise NotFoundError(f"Quotation '{quotation_id}' not found.")
        return quote

    def _build_address_snapshot(self, account: Optional[Account], address_type: str) -> Dict[str, Any]:
        if not account:
            raise AppException(
                status_code=422,
                message="Opportunity is missing an Account for address snapshot.",
                error_code="MISSING_ADDRESS_SNAPSHOT",
            )
        addr_type = (address_type or "BILLING").strip().upper()
        if addr_type not in ("BILLING", "SHIPPING"):
            addr_type = "BILLING"

        if addr_type == "SHIPPING":
            plot = account.shipping_office_plot_number or account.office_plot_number
            street = account.shipping_street_address or account.street_address or account.shipping_address
            city = account.shipping_city or account.city
            state = account.shipping_state or account.state
            pin_code = account.shipping_pin_code or account.pin_code
            country = account.shipping_country or account.country or "India"
        else:
            plot = account.billing_office_plot_number or account.office_plot_number
            street = account.billing_street_address or account.street_address or account.billing_address or account.address
            city = account.billing_city or account.city
            state = account.billing_state or account.state
            pin_code = account.billing_pin_code or account.pin_code
            country = account.billing_country or account.country or "India"

        return {
            "type": addr_type,
            "company_name": account.name,
            "office_plot_number": plot,
            "street_address": street,
            "city": city,
            "state": state,
            "pin_code": pin_code,
            "country": country,
            "gstin": account.gst_number,
        }

    def _validate_address_snapshot_complete(self, snap: Dict[str, Any]) -> None:
        missing = [k for k in ("company_name", "city", "state", "country") if not (snap.get(k) and str(snap[k]).strip())]
        if missing:
            raise AppException(
                status_code=422,
                message=f"Selected Account address snapshot is incomplete (missing: {', '.join(missing)}).",
                error_code="MISSING_ADDRESS_SNAPSHOT",
                details={"missingFields": missing},
            )

    def _format_quotation(self, q: OpportunityQuotation, linked_pi: Optional[ProformaInvoice] = None) -> Dict[str, Any]:
        if linked_pi is None:
            linked_pi = (
                self.db.query(ProformaInvoice)
                .filter(ProformaInvoice.quotation_id == q.id)
                .order_by(ProformaInvoice.created_at.desc())
                .first()
            )
        items = sorted(q.items or [], key=lambda it: (it.sr_no or 1, it.created_at or datetime.min))
        return {
            "id": q.id,
            "quotationNumber": q.quotation_number,
            "opportunityId": q.opportunity_id,
            "opportunityCode": q.opportunity.opportunity_id if q.opportunity else None,
            "opportunityName": q.opportunity.name if q.opportunity else None,
            "accountId": q.opportunity.account_id if q.opportunity else None,
            "accountName": q.opportunity.account.name if (q.opportunity and q.opportunity.account) else None,
            "revisionNumber": q.revision_number,
            "version": q.version,
            "parentVersionId": q.parent_version_id,
            "isActive": bool(q.is_active),
            "status": q.status,
            "title": q.title,
            "referenceName": q.reference_name or q.title,
            "selectedAddressType": q.selected_address_type or "BILLING",
            "addressSnapshot": q.address_snapshot,
            "kindAttentionTitle": q.kind_attention_title,
            "kindAttentionName": q.kind_attention_name,
            "subtotal": float(q.subtotal or 0),
            "discountAmount": float(q.discount_amount or 0),
            "taxType": q.tax_type,
            "taxConfigurationId": q.tax_configuration_id,
            "cgstAmount": float(q.cgst_amount or 0),
            "sgstAmount": float(q.sgst_amount or 0),
            "igstAmount": float(q.igst_amount or 0),
            "totalTax": float(q.total_tax or 0),
            "amount": float(q.amount or 0),
            "currency": q.currency,
            "quotationDate": q.quotation_date.isoformat() if q.quotation_date else None,
            "validUntilDate": q.valid_until_date.isoformat() if q.valid_until_date else None,
            "termsAndConditions": q.terms_and_conditions,
            "notes": q.notes,
            "activatedAt": q.activated_at.isoformat() if q.activated_at else None,
            "activatedById": q.activated_by_id,
            "deactivatedAt": q.deactivated_at.isoformat() if q.deactivated_at else None,
            "deactivatedById": q.deactivated_by_id,
            "deactivationReason": q.deactivation_reason,
            "piId": linked_pi.id if linked_pi else None,
            "piNumber": linked_pi.pi_number if linked_pi else None,
            "piIsActive": bool(linked_pi.is_active) if linked_pi else None,
            "piStatus": linked_pi.status if linked_pi else None,
            "lifecycleOrigin": linked_pi.lifecycle_origin if linked_pi else None,
            "createdAt": q.created_at.isoformat() if q.created_at else None,
            "updatedAt": q.updated_at.isoformat() if q.updated_at else None,
            "items": [
                {
                    "id": it.id,
                    "srNo": it.sr_no or idx,
                    "itemType": it.item_type,
                    "serviceId": it.service_id,
                    "itemCode": it.item_code,
                    "itemName": it.item_name,
                    "description": it.description,
                    "billingUnit": it.billing_unit,
                    "quantity": float(it.quantity),
                    "standardPrice": float(it.standard_price or 0),
                    "unitPrice": float(it.unit_price or 0),
                    "discountAmount": float(it.discount_amount or 0),
                    "totalPrice": float(it.total_price or 0),
                    "currency": it.currency,
                    "notes": it.notes,
                }
                for idx, it in enumerate(items, start=1)
            ],
        }

    def _validate_and_prepare_service_items(
        self,
        items_input: List[Any],
        currency: str,
    ) -> Tuple[List[Dict[str, Any]], Decimal]:
        """
        Services-only selector + zero GST/discount during Draft saving (P3-DEC-03).
        """
        prepared: List[Dict[str, Any]] = []
        subtotal = Decimal("0.00")

        for idx, raw in enumerate(items_input, start=1):
            item_type = (getattr(raw, "itemType", None) or "SERVICE").strip().upper()
            if item_type != "SERVICE":
                raise ValidationError("Quotations accept active Services only; Packages, Add-ons, and custom items are disabled.")

            service_id = getattr(raw, "serviceId", None)
            svc = self.db.query(Service).options(joinedload(Service.billing_unit)).filter(
                Service.id == service_id,
                Service.is_deleted == False,
                Service.is_active == True,
            ).first()
            if not svc:
                raise ValidationError(f"Active service '{service_id}' not found.")

            qty = Decimal(str(getattr(raw, "quantity", 0)))
            if qty <= Decimal("0"):
                raise ValidationError(f"Quantity must be greater than zero for '{svc.name}'.")

            raw_price = getattr(raw, "unitPrice", None)
            unit_price = Decimal(str(raw_price if raw_price is not None else svc.standard_price))
            if unit_price < Decimal("0"):
                raise ValidationError(f"Unit price cannot be negative for '{svc.name}'.")

            line_gross = money(qty * unit_price)
            subtotal += line_gross

            prepared.append({
                "sr_no": getattr(raw, "srNo", None) or idx,
                "service": svc,
                "quantity": qty,
                "standard_price": Decimal(str(svc.standard_price or 0)),
                "unit_price": unit_price,
                "total_price": line_gross,
                "currency": currency,
                "notes": _clean(getattr(raw, "notes", None)),
            })

        return prepared, money(subtotal)

    def _insert_draft_items(self, quotation_id: str, prepared_items: List[Dict[str, Any]]) -> None:
        for entry in prepared_items:
            svc: Service = entry["service"]
            unit_label = svc.billing_unit.name if svc.billing_unit else None
            self.db.add(
                OpportunityQuotationItem(
                    quotation_id=quotation_id,
                    sr_no=entry["sr_no"],
                    item_type="SERVICE",
                    service_id=svc.id,
                    item_code=svc.service_code,
                    item_name=svc.name,
                    description=svc.description,
                    billing_unit=unit_label,
                    quantity=entry["quantity"],
                    standard_price=entry["standard_price"],
                    unit_price=entry["unit_price"],
                    discount_amount=Decimal("0.00"),
                    total_price=entry["total_price"],
                    currency=entry["currency"],
                    notes=entry["notes"],
                    taxable_amount=entry["total_price"],
                    cgst_rate=Decimal("0.00"),
                    cgst_amount=Decimal("0.00"),
                    sgst_rate=Decimal("0.00"),
                    sgst_amount=Decimal("0.00"),
                    igst_rate=Decimal("0.00"),
                    igst_amount=Decimal("0.00"),
                    total_tax=Decimal("0.00"),
                    final_total=entry["total_price"],
                )
            )

    def _emit_audit(
        self,
        actor: CurrentUser,
        action: str,
        entity_type: str,
        record_id: str,
        details: str,
        version_reference: Optional[str] = None,
        reason: Optional[str] = None,
        request: Optional[Request] = None,
        commit: bool = True,
    ) -> None:
        self.audit_service.log(
            action=action,
            request=request,
            application="CRM",
            actor_user_id=str(actor.id) if getattr(actor, "id", None) else None,
            performed_by_employee_id=getattr(actor, "employee_id", None) or (str(actor.id) if getattr(actor, "id", None) else None),
            performed_by_name=getattr(actor, "name", None) or getattr(actor, "username", None),
            role_used=getattr(actor, "active_role", None),
            entity_type=entity_type,
            version_reference=version_reference,
            reason=reason,
            target_info={"recordId": record_id, "details": details},
            commit=commit,
        )

    # =========================================================================
    # 1. COMMERCIAL WORKSPACE LISTING & QUOTATION READS
    # =========================================================================
    def get_commercial_opportunities(
        self,
        tab: str = "quotations",
        search: Optional[str] = None,
        status: Optional[str] = None,
        page: int = 1,
        page_size: int = 25,
    ) -> Dict[str, Any]:
        query = self.db.query(Opportunity).options(
            joinedload(Opportunity.account),
            joinedload(Opportunity.quotations),
            joinedload(Opportunity.proforma_invoices).joinedload(ProformaInvoice.revisions),
        )
        if search and search.strip():
            s = f"%{search.strip().lower()}%"
            query = query.outerjoin(Account, Opportunity.account_id == Account.id).filter(
                or_(
                    func.lower(Opportunity.opportunity_id).like(s),
                    func.lower(Opportunity.name).like(s),
                    func.lower(Account.name).like(s),
                )
            )

        all_opps = query.order_by(Opportunity.created_at.desc()).all()
        rows = []
        for opp in all_opps:
            quotes = sorted(opp.quotations or [], key=lambda q: q.revision_number or 0, reverse=True)
            pis = sorted(opp.proforma_invoices or [], key=lambda p: p.created_at or datetime.min, reverse=True)
            active_quote = next((q for q in quotes if q.is_active), None)
            latest_quote = quotes[0] if quotes else None
            active_pi = next((p for p in pis if p.is_active), None)

            agg_status = "Activated" if active_quote else "Draft"
            if tab == "invoices":
                if not pis:
                    continue
                if status:
                    norm_status = status.strip().upper()
                    if norm_status == "ACTIVE" and not active_pi:
                        continue
                    if norm_status in ("ISSUED", "SUPERSEDED", "INACTIVE") and not any(
                        (not p.is_active) and (p.status or "").upper() == "ISSUED" for p in pis
                    ):
                        continue
            elif status and status in ("Activated", "Draft") and agg_status != status:
                continue

            active_pi_rev = active_pi.current_revision if active_pi else (pis[0].current_revision if pis else None)
            superseded_pi = next((p for p in pis if not p.is_active), None)
            rows.append({
                "id": opp.id,
                "opportunityId": opp.opportunity_id,
                "name": opp.name,
                "stage": opp.stage,
                "status": opp.status,
                "commercialStatus": agg_status,
                "currency": opp.currency or "INR",
                "accountId": opp.account_id,
                "accountName": opp.account.name if opp.account else "",
                "quotationNumber": latest_quote.quotation_number if latest_quote else None,
                "quotationCount": len(quotes),
                "activeQuotation": {
                    "id": active_quote.id,
                    "quotationNumber": active_quote.quotation_number,
                    "version": active_quote.version,
                    "referenceName": active_quote.reference_name or active_quote.title,
                    "amount": float(active_quote.amount or 0),
                    "currency": active_quote.currency,
                } if active_quote else None,
                "latestQuotation": {
                    "id": latest_quote.id,
                    "quotationNumber": latest_quote.quotation_number,
                    "version": latest_quote.version,
                    "status": latest_quote.status,
                    "referenceName": latest_quote.reference_name or latest_quote.title,
                    "amount": float(latest_quote.amount or 0),
                    "currency": latest_quote.currency,
                } if latest_quote else None,
                "piCount": len(pis),
                "activePi": {
                    "id": active_pi.id,
                    "piNumber": active_pi.pi_number,
                    "status": active_pi.status,
                    "isActive": True,
                    "lifecycleOrigin": active_pi.lifecycle_origin,
                    "grandTotal": float(active_pi_rev.grand_total) if active_pi_rev else 0.0,
                    "currency": active_pi_rev.currency if active_pi_rev else (opp.currency or "INR"),
                } if active_pi else None,
                "latestPi": {
                    "id": pis[0].id,
                    "piNumber": pis[0].pi_number,
                    "status": pis[0].status,
                    "isActive": bool(pis[0].is_active),
                    "lifecycleOrigin": pis[0].lifecycle_origin,
                    "grandTotal": float(pis[0].current_revision.grand_total) if pis[0].current_revision else 0.0,
                    "currency": pis[0].current_revision.currency if pis[0].current_revision else (opp.currency or "INR"),
                } if pis else None,
                "supersededPi": {
                    "id": superseded_pi.id,
                    "piNumber": superseded_pi.pi_number,
                    "status": superseded_pi.status,
                    "isActive": bool(superseded_pi.is_active),
                    "lifecycleOrigin": superseded_pi.lifecycle_origin,
                    "grandTotal": float(superseded_pi.current_revision.grand_total) if superseded_pi.current_revision else 0.0,
                    "currency": superseded_pi.current_revision.currency if superseded_pi.current_revision else (opp.currency or "INR"),
                } if superseded_pi else None,
            })

        total = len(rows)
        start = (page - 1) * page_size
        paged = rows[start:start + page_size]
        return {
            "success": True,
            "tab": tab,
            "total": total,
            "page": page,
            "pageSize": page_size,
            "opportunities": paged,
        }

    def list_opportunity_quotations(self, opp_id: str) -> Dict[str, Any]:
        opp = self._get_opportunity_or_404(opp_id)
        quotes = (
            self.db.query(OpportunityQuotation)
            .options(joinedload(OpportunityQuotation.items), joinedload(OpportunityQuotation.opportunity).joinedload(Opportunity.account))
            .filter(OpportunityQuotation.opportunity_id == opp.id)
            .order_by(OpportunityQuotation.revision_number.desc())
            .all()
        )
        pis_by_quote = {
            p.quotation_id: p
            for p in self.db.query(ProformaInvoice)
            .filter(ProformaInvoice.opportunity_id == opp.id, ProformaInvoice.quotation_id.isnot(None))
            .all()
        }
        formatted = [self._format_quotation(q, linked_pi=pis_by_quote.get(q.id)) for q in quotes]
        active = next((f for f in formatted if f["isActive"]), None)
        acc = opp.account
        return {
            "success": True,
            "opportunity": {
                "id": opp.id,
                "opportunityId": opp.opportunity_id,
                "name": opp.name,
                "stage": opp.stage,
                "status": opp.status,
                "currency": opp.currency or "INR",
                "account": {
                    "id": acc.id,
                    "accountId": acc.account_id,
                    "name": acc.name,
                    "gstNumber": acc.gst_number,
                    "billingAddress": self._build_address_snapshot(acc, "BILLING"),
                    "shippingAddress": self._build_address_snapshot(acc, "SHIPPING"),
                } if acc else None,
            },
            "count": len(formatted),
            "activeQuotation": active,
            "quotations": formatted,
        }

    def get_quotation_detail(self, quotation_id: str) -> Dict[str, Any]:
        q = self._get_quotation_or_404(quotation_id)
        acc = q.opportunity.account if q.opportunity else None
        return {
            "success": True,
            "quotation": self._format_quotation(q),
            "accountAddresses": {
                "BILLING": self._build_address_snapshot(acc, "BILLING"),
                "SHIPPING": self._build_address_snapshot(acc, "SHIPPING"),
            } if acc else None,
        }

    # =========================================================================
    # 2. DRAFT CREATION, IN-PLACE EDIT & VERSION CLONING (P3-DEC-01, P3-DEC-03)
    # =========================================================================
    def create_draft_quotation(
        self,
        actor: CurrentUser,
        opp_id: str,
        payload: CommercialQuotationDraftRequest,
        request: Optional[Request] = None,
    ) -> Dict[str, Any]:
        if not is_crm_commercial_writer(actor):
            raise PermissionDeniedError("Not authorized to create quotations.")

        opp = self._get_opportunity_or_404(opp_id, for_update=True)
        currency = (payload.currency or opp.currency or "INR").strip().upper()
        if currency not in APPROVED_CURRENCIES:
            raise ValidationError(f"Unsupported currency '{currency}'.")

        existing_quotes = (
            self.db.query(OpportunityQuotation)
            .filter(OpportunityQuotation.opportunity_id == opp.id)
            .order_by(OpportunityQuotation.revision_number.desc())
            .all()
        )
        # P3-DEC-01: One quotation number per Opportunity; sequential versions V1, V2, V3...
        if existing_quotes:
            quotation_number = existing_quotes[0].quotation_number
            next_rev = max(q.revision_number for q in existing_quotes) + 1
        else:
            quotation_number = get_next_sequence_id(self.db, "QUOTATION", "QT", padding=5, commit=False)
            next_rev = 1

        prepared_items, pre_tax_subtotal = self._validate_and_prepare_service_items(payload.items, currency)
        ref_name = _clean(payload.referenceName) or _clean(payload.title) or f"Quotation for {opp.name}"

        # Insert with 0.00 totals first so PG trg_quotation_insert_guard validates clean Draft INSERT
        q = OpportunityQuotation(
            quotation_number=quotation_number,
            opportunity_id=opp.id,
            revision_number=next_rev,
            version=f"V{next_rev}",
            parent_version_id=None,
            is_active=False,
            status="Draft",
            title=ref_name,
            reference_name=ref_name,
            selected_address_type=payload.selectedAddressType,
            address_snapshot=None,
            kind_attention_title=payload.kindAttentionTitle,
            kind_attention_name=_clean(payload.kindAttentionName),
            amount=Decimal("0.00"),
            subtotal=Decimal("0.00"),
            tax_type="INTRA_STATE",
            tax_configuration_id=None,
            cgst_amount=Decimal("0.00"),
            sgst_amount=Decimal("0.00"),
            igst_amount=Decimal("0.00"),
            total_tax=Decimal("0.00"),
            discount_amount=Decimal("0.00"),
            currency=currency,
            quotation_date=payload.quotationDate or py_date.today(),
            valid_until_date=payload.validUntilDate,
            terms_and_conditions=payload.termsAndConditions,
            notes=payload.notes,
            created_by_id=str(actor.id) if getattr(actor, "id", None) else None,
            updated_by_id=str(actor.id) if getattr(actor, "id", None) else None,
        )
        self.db.add(q)
        self.db.flush()

        if prepared_items:
            self._insert_draft_items(q.id, prepared_items)
            q.subtotal = pre_tax_subtotal
            q.amount = pre_tax_subtotal
            self.db.flush()

        if opp.stage == "Enquiry":
            record_opportunity_stage_transition(
                db=self.db,
                opp=opp,
                new_stage="Offer",
                triggering_event="FIRST_QUOTATION_CREATED",
                actor=actor,
                remarks=f"Draft quotation {q.quotation_number} {q.version} created",
                commit=False,
            )

        self._emit_audit(
            actor=actor,
            action="CRM_QUOTATION_CREATED",
            entity_type="QUOTATION",
            record_id=q.id,
            version_reference=f"{q.quotation_number} {q.version}",
            details=f"Created Draft quotation {q.quotation_number} {q.version}.",
            request=request,
            commit=False,
        )
        if prepared_items:
            self._emit_audit(
                actor=actor,
                action="CRM_QUOTATION_ITEMS_UPDATED",
                entity_type="QUOTATION",
                record_id=q.id,
                version_reference=f"{q.quotation_number} {q.version}",
                details=f"Initialized {len(prepared_items)} service item(s) on Draft {q.quotation_number} {q.version}.",
                request=request,
                commit=False,
            )

        self.db.commit()
        self.db.refresh(q)
        return self.get_quotation_detail(q.id)

    def update_draft_quotation(
        self,
        actor: CurrentUser,
        quotation_id: str,
        payload: CommercialQuotationDraftRequest,
        request: Optional[Request] = None,
    ) -> Dict[str, Any]:
        if not is_crm_commercial_writer(actor):
            raise PermissionDeniedError("Not authorized to edit quotations.")

        q = self._get_quotation_or_404(quotation_id, for_update=True)
        if q.status != "Draft" or q.is_active:
            self._emit_audit(
                actor=actor,
                action="CRM_QUOTATION_IMMUTABLE_BLOCKED",
                entity_type="QUOTATION",
                record_id=q.id,
                version_reference=f"{q.quotation_number} {q.version}",
                details=f"Blocked edit attempt on non-Draft quotation {q.quotation_number} {q.version} (status={q.status}).",
                request=request,
                commit=True,
            )
            raise AppException(
                status_code=409,
                message=f"Quotation {q.quotation_number} {q.version} is '{q.status}' and immutable. Create a new version instead.",
                error_code="QUOTATION_IMMUTABLE",
            )

        currency = (payload.currency or q.currency or "INR").strip().upper()
        if currency not in APPROVED_CURRENCIES:
            raise ValidationError(f"Unsupported currency '{currency}'.")

        prepared_items, pre_tax_subtotal = self._validate_and_prepare_service_items(payload.items, currency)
        ref_name = _clean(payload.referenceName) or _clean(payload.title) or q.reference_name or q.title

        q.reference_name = ref_name
        q.title = ref_name
        q.selected_address_type = payload.selectedAddressType
        q.kind_attention_title = payload.kindAttentionTitle
        q.kind_attention_name = _clean(payload.kindAttentionName)
        q.currency = currency
        if payload.quotationDate is not None:
            q.quotation_date = payload.quotationDate
        q.valid_until_date = payload.validUntilDate
        q.terms_and_conditions = payload.termsAndConditions
        q.notes = payload.notes
        q.subtotal = pre_tax_subtotal
        q.amount = pre_tax_subtotal
        q.cgst_amount = Decimal("0.00")
        q.sgst_amount = Decimal("0.00")
        q.igst_amount = Decimal("0.00")
        q.total_tax = Decimal("0.00")
        q.discount_amount = Decimal("0.00")
        q.updated_by_id = str(actor.id) if getattr(actor, "id", None) else None
        q.updated_at = datetime.now(timezone.utc)

        self.db.query(OpportunityQuotationItem).filter(
            OpportunityQuotationItem.quotation_id == q.id
        ).delete()
        self.db.flush()

        if prepared_items:
            self._insert_draft_items(q.id, prepared_items)

        self._emit_audit(
            actor=actor,
            action="CRM_QUOTATION_UPDATED",
            entity_type="QUOTATION",
            record_id=q.id,
            version_reference=f"{q.quotation_number} {q.version}",
            details=f"Updated Draft quotation {q.quotation_number} {q.version}.",
            request=request,
            commit=False,
        )
        self._emit_audit(
            actor=actor,
            action="CRM_QUOTATION_ITEMS_UPDATED",
            entity_type="QUOTATION",
            record_id=q.id,
            version_reference=f"{q.quotation_number} {q.version}",
            details=f"Updated {len(prepared_items)} service item(s) on Draft {q.quotation_number} {q.version}.",
            request=request,
            commit=False,
        )
        self.db.commit()
        self.db.refresh(q)
        return self.get_quotation_detail(q.id)

    def clone_quotation_version(
        self,
        actor: CurrentUser,
        quotation_id: str,
        request: Optional[Request] = None,
    ) -> Dict[str, Any]:
        if not is_crm_commercial_writer(actor):
            raise PermissionDeniedError("Not authorized to clone quotation versions.")

        src = self._get_quotation_or_404(quotation_id)
        opp = self._get_opportunity_or_404(src.opportunity_id, for_update=True)
        max_rev = (
            self.db.query(func.max(OpportunityQuotation.revision_number))
            .filter(OpportunityQuotation.opportunity_id == opp.id)
            .scalar()
            or src.revision_number
        )
        next_rev = int(max_rev) + 1

        new_q = OpportunityQuotation(
            quotation_number=src.quotation_number,
            opportunity_id=opp.id,
            revision_number=next_rev,
            version=f"V{next_rev}",
            parent_version_id=src.id,
            is_active=False,
            status="Draft",
            title=src.reference_name or src.title,
            reference_name=src.reference_name or src.title,
            selected_address_type=src.selected_address_type or "BILLING",
            address_snapshot=None,
            kind_attention_title=src.kind_attention_title,
            kind_attention_name=src.kind_attention_name,
            amount=Decimal("0.00"),
            subtotal=Decimal("0.00"),
            tax_type="INTRA_STATE",
            tax_configuration_id=None,
            cgst_amount=Decimal("0.00"),
            sgst_amount=Decimal("0.00"),
            igst_amount=Decimal("0.00"),
            total_tax=Decimal("0.00"),
            discount_amount=Decimal("0.00"),
            currency=src.currency or "INR",
            quotation_date=py_date.today(),
            valid_until_date=src.valid_until_date,
            terms_and_conditions=src.terms_and_conditions,
            notes=src.notes,
            created_by_id=str(actor.id) if getattr(actor, "id", None) else None,
            updated_by_id=str(actor.id) if getattr(actor, "id", None) else None,
        )
        self.db.add(new_q)
        self.db.flush()

        pre_tax_subtotal = Decimal("0.00")
        src_items = sorted(src.items or [], key=lambda it: (it.sr_no or 1, it.created_at or datetime.min))
        for idx, it in enumerate(src_items, start=1):
            qty = Decimal(str(it.quantity or 1))
            rate = Decimal(str(it.unit_price or 0))
            line_gross = money(qty * rate)
            pre_tax_subtotal += line_gross
            self.db.add(
                OpportunityQuotationItem(
                    quotation_id=new_q.id,
                    sr_no=it.sr_no or idx,
                    item_type="SERVICE",
                    service_id=it.service_id,
                    item_code=it.item_code,
                    item_name=it.item_name,
                    description=it.description,
                    billing_unit=it.billing_unit,
                    quantity=qty,
                    standard_price=it.standard_price,
                    unit_price=rate,
                    discount_amount=Decimal("0.00"),
                    total_price=line_gross,
                    currency=new_q.currency,
                    notes=it.notes,
                    taxable_amount=line_gross,
                    cgst_rate=Decimal("0.00"),
                    cgst_amount=Decimal("0.00"),
                    sgst_rate=Decimal("0.00"),
                    sgst_amount=Decimal("0.00"),
                    igst_rate=Decimal("0.00"),
                    igst_amount=Decimal("0.00"),
                    total_tax=Decimal("0.00"),
                    final_total=line_gross,
                )
            )

        new_q.subtotal = money(pre_tax_subtotal)
        new_q.amount = money(pre_tax_subtotal)
        self._emit_audit(
            actor=actor,
            action="CRM_QUOTATION_VERSION_CREATED",
            entity_type="QUOTATION",
            record_id=new_q.id,
            version_reference=f"{new_q.quotation_number} {new_q.version}",
            details=f"Cloned {new_q.quotation_number} {new_q.version} from {src.version}.",
            request=request,
            commit=False,
        )
        self.db.commit()
        self.db.refresh(new_q)
        return self.get_quotation_detail(new_q.id)

    # =========================================================================
    # 3. EXPLICIT DEACTIVATE & ORPHANED PI RECONCILIATION (DEC-06, UQ-03)
    # =========================================================================
    def deactivate_quotation(
        self,
        actor: CurrentUser,
        quotation_id: str,
        reason: Optional[str] = None,
        request: Optional[Request] = None,
    ) -> Dict[str, Any]:
        if not is_crm_commercial_writer(actor):
            raise PermissionDeniedError("Not authorized to deactivate quotations.")

        q = self._get_quotation_or_404(quotation_id, for_update=True)
        if q.status != "Activated" or not q.is_active:
            raise AppException(
                status_code=409,
                message=f"Only an Activated quotation can be deactivated (current status={q.status}).",
                error_code="INVALID_QUOTATION_STATE",
            )

        clean_reason = (reason or "").strip() or "Deactivated by user"
        now_utc = datetime.now(timezone.utc)
        actor_id = str(actor.id) if getattr(actor, "id", None) else None

        if self._is_pg() and self._has_pg_function("fn_deactivate_quotation"):
            q_audit_id = str(uuid.uuid4())
            pi_audit_id = str(uuid.uuid4())
            self.db.execute(
                text(
                    "SELECT fn_deactivate_quotation("
                    ":qid, :actor_uid, :emp_id, :actor_name, :role_used, :reason, :q_aud, :pi_aud)"
                ),
                {
                    "qid": q.id,
                    "actor_uid": actor_id,
                    "emp_id": getattr(actor, "employee_id", None) or actor_id,
                    "actor_name": getattr(actor, "name", None) or getattr(actor, "username", None),
                    "role_used": getattr(actor, "active_role", None),
                    "reason": clean_reason,
                    "q_aud": q_audit_id,
                    "pi_aud": pi_audit_id,
                },
            )
            self.db.commit()
            self.db.expire_all()
            return self.get_quotation_detail(q.id)

        self.db.info["allow_quotation_deactivation"] = True
        self.db.info["allow_pi_deactivation"] = True
        try:
            q.status = "Deactivated"
            q.is_active = False
            q.deactivated_at = now_utc
            q.deactivated_by_id = actor_id
            q.deactivation_reason = clean_reason
            q.updated_at = now_utc
            q.updated_by_id = actor_id

            linked_pi = (
                self.db.query(ProformaInvoice)
                .filter(ProformaInvoice.quotation_id == q.id, ProformaInvoice.is_active == True)
                .first()
            )
            if linked_pi:
                linked_pi.is_active = False
                linked_pi.deactivated_at = now_utc
                linked_pi.deactivated_by_id = actor_id
                linked_pi.updated_at = now_utc
                self._emit_audit(
                    actor=actor,
                    action="CRM_PROFORMA_INVOICE_DEACTIVATED",
                    entity_type="PROFORMA_INVOICE",
                    record_id=linked_pi.id,
                    version_reference=linked_pi.pi_number,
                    reason=clean_reason,
                    details=f"Deactivated PI {linked_pi.pi_number} alongside quotation {q.quotation_number} {q.version}.",
                    request=request,
                    commit=False,
                )

            self._emit_audit(
                actor=actor,
                action="CRM_QUOTATION_DEACTIVATED",
                entity_type="QUOTATION",
                record_id=q.id,
                version_reference=f"{q.quotation_number} {q.version}",
                reason=clean_reason,
                details=f"Deactivated quotation {q.quotation_number} {q.version}.",
                request=request,
                commit=False,
            )
            self.db.commit()
        finally:
            self.db.info.pop("allow_quotation_deactivation", None)
            self.db.info.pop("allow_pi_deactivation", None)

        self.db.refresh(q)
        return self.get_quotation_detail(q.id)

    def reconcile_deactivate_pi(
        self,
        actor: CurrentUser,
        pi_id: str,
        reason: str,
        request: Optional[Request] = None,
    ) -> Dict[str, Any]:
        if not is_crm_admin_only(actor):
            raise PermissionDeniedError("Only CRM_ADMIN may reconcile orphaned active Proforma Invoices.")

        clean_reason = (reason or "").strip()
        if not clean_reason:
            raise AppException(status_code=422, message="Mandatory reason required.", error_code="REASON_REQUIRED")

        pi = self.db.query(ProformaInvoice).filter(
            or_(ProformaInvoice.id == pi_id, ProformaInvoice.pi_number == pi_id)
        ).first()
        if not pi:
            raise NotFoundError(f"Proforma Invoice '{pi_id}' not found.")
        if not pi.is_active:
            raise AppException(
                status_code=409,
                message=f"Proforma Invoice '{pi.pi_number}' is already inactive.",
                error_code="INVALID_PI_STATE",
            )
        if pi.quotation_id:
            linked_q = self.db.query(OpportunityQuotation).filter(OpportunityQuotation.id == pi.quotation_id).first()
            if linked_q and linked_q.status == "Activated" and linked_q.is_active:
                raise AppException(
                    status_code=409,
                    message=f"Linked quotation {linked_q.quotation_number} {linked_q.version} is active; deactivate the quotation instead.",
                    error_code="LINKED_QUOTATION_IS_ACTIVE",
                )

        actor_id = str(actor.id) if getattr(actor, "id", None) else None
        now_utc = datetime.now(timezone.utc)

        if self._is_pg() and self._has_pg_function("fn_reconcile_deactivate_pi"):
            self.db.execute(
                text(
                    "SELECT fn_reconcile_deactivate_pi("
                    ":pi_id, :actor_uid, :emp_id, :actor_name, :role_used, :reason, :aud_id)"
                ),
                {
                    "pi_id": pi.id,
                    "actor_uid": actor_id,
                    "emp_id": getattr(actor, "employee_id", None) or actor_id,
                    "actor_name": getattr(actor, "name", None) or getattr(actor, "username", None),
                    "role_used": getattr(actor, "active_role", None),
                    "reason": clean_reason,
                    "aud_id": str(uuid.uuid4()),
                },
            )
            self.db.commit()
            self.db.expire_all()
        else:
            self.db.info["allow_pi_deactivation"] = True
            try:
                pi.is_active = False
                pi.deactivated_at = now_utc
                pi.deactivated_by_id = actor_id
                pi.updated_at = now_utc
                self._emit_audit(
                    actor=actor,
                    action="CRM_ORPHANED_PI_RECONCILED_DEACTIVATED",
                    entity_type="PROFORMA_INVOICE",
                    record_id=pi.id,
                    version_reference=pi.pi_number,
                    reason=clean_reason,
                    details=f"Orphaned/legacy active PI {pi.pi_number} reconciled inactive.",
                    request=request,
                    commit=False,
                )
                self.db.commit()
            finally:
                self.db.info.pop("allow_pi_deactivation", None)

        return {
            "success": True,
            "message": f"Proforma Invoice {pi.pi_number} reconciled inactive.",
            "proformaInvoiceId": pi.id,
            "piNumber": pi.pi_number,
            "isActive": False,
            "status": pi.status,
        }

    # =========================================================================
    # 4. ATOMIC IDEMPOTENT QUOTATION ACTIVATION -> ISSUE PI (P3-DEC-02, DEC-03)
    # =========================================================================
    def _has_pg_function(self, fn_name: str) -> bool:
        row = self.db.execute(
            text(
                "SELECT 1 FROM pg_catalog.pg_proc p "
                "JOIN pg_catalog.pg_namespace n ON n.oid = p.pronamespace "
                "WHERE n.nspname = pg_catalog.current_schema() AND p.proname = :fn"
            ),
            {"fn": fn_name},
        ).first()
        return row is not None

    def activate_quotation(
        self,
        actor: CurrentUser,
        quotation_id: str,
        payload: QuotationActivateRequest,
        request: Optional[Request] = None,
    ) -> Dict[str, Any]:
        if not is_crm_commercial_writer(actor):
            raise PermissionDeniedError("Not authorized to activate quotations.")

        q = self._get_quotation_or_404(quotation_id)
        opp = self._get_opportunity_or_404(q.opportunity_id, for_update=True)
        q = self._get_quotation_or_404(q.id, for_update=True)

        # Idempotency checks
        if q.status == "Activated":
            if q.activation_idempotency_key and q.activation_idempotency_key == payload.idempotencyKey:
                existing_pi = (
                    self.db.query(ProformaInvoice)
                    .filter(ProformaInvoice.quotation_id == q.id, ProformaInvoice.lifecycle_origin == "ACTIVATION")
                    .first()
                )
                return {
                    "success": True,
                    "idempotentReplay": True,
                    "quotation": self._format_quotation(q, linked_pi=existing_pi),
                    "proformaInvoiceId": existing_pi.id if existing_pi else None,
                    "piNumber": existing_pi.pi_number if existing_pi else None,
                }
            raise AppException(
                status_code=409,
                message=f"Quotation {q.quotation_number} {q.version} is already Activated.",
                error_code="QUOTATION_ALREADY_ACTIVATED",
            )

        existing_idem_quote = (
            self.db.query(OpportunityQuotation)
            .filter(
                OpportunityQuotation.activation_idempotency_key == payload.idempotencyKey,
                OpportunityQuotation.id != q.id,
            )
            .first()
        )
        if existing_idem_quote:
            raise AppException(
                status_code=409,
                message="Idempotency key has already been used by another quotation.",
                error_code="IDEMPOTENCY_KEY_REUSED",
            )

        if q.status != "Draft":
            raise AppException(
                status_code=409,
                message=f"Quotation {q.quotation_number} {q.version} is '{q.status}' and cannot be activated.",
                error_code="INVALID_QUOTATION_STATE",
            )

        prior_activation_pi = (
            self.db.query(ProformaInvoice)
            .filter(ProformaInvoice.quotation_id == q.id, ProformaInvoice.lifecycle_origin == "ACTIVATION")
            .first()
        )
        if prior_activation_pi:
            raise AppException(
                status_code=409,
                message=f"Proforma Invoice {prior_activation_pi.pi_number} already exists for this quotation version.",
                error_code="PI_ALREADY_EXISTS_FOR_VERSION",
            )

        # Explicit active conflict guard (DEC-06 — never auto-deactivate silently)
        other_active_q = (
            self.db.query(OpportunityQuotation)
            .filter(
                OpportunityQuotation.opportunity_id == opp.id,
                OpportunityQuotation.is_active == True,
                OpportunityQuotation.id != q.id,
            )
            .first()
        )
        active_pi = (
            self.db.query(ProformaInvoice)
            .filter(
                ProformaInvoice.opportunity_id == opp.id,
                ProformaInvoice.is_active == True,
            )
            .first()
        )
        if other_active_q or active_pi:
            resolution_mode = "DEACTIVATE_QUOTATION" if other_active_q else "ADMIN_RECONCILE_ORPHANED_PI"
            self._emit_audit(
                actor=actor,
                action="CRM_QUOTATION_ACTIVATION_CONFLICT",
                entity_type="QUOTATION",
                record_id=q.id,
                version_reference=f"{q.quotation_number} {q.version}",
                details=f"Activation blocked due to existing active record (resolutionMode={resolution_mode}).",
                request=request,
                commit=True,
            )
            raise AppException(
                status_code=409,
                message="An active quotation or active Proforma Invoice already exists for this Opportunity.",
                error_code="ACTIVE_QUOTATION_EXISTS",
                extra_fields={
                    "activeQuotationId": other_active_q.id if other_active_q else None,
                    "activeQuotationNumber": other_active_q.quotation_number if other_active_q else None,
                    "activeVersion": other_active_q.version if other_active_q else None,
                    "activePiId": active_pi.id if active_pi else None,
                    "activePiNumber": active_pi.pi_number if active_pi else None,
                    "activePiStatus": active_pi.status if active_pi else None,
                    "activePiLifecycleOrigin": active_pi.lifecycle_origin if active_pi else None,
                    "resolutionMode": resolution_mode,
                },
            )

        # Validate line items
        q_items = sorted(q.items or [], key=lambda it: (it.sr_no or 1, it.created_at or datetime.min))
        if not q_items:
            raise ValidationError("Quotation must contain at least one service item before activation.")

        # Apply optional per-line activation discounts (UQ-02; Draft remains 0.00 per DEC-03)
        discount_by_id: Dict[str, Decimal] = {}
        discount_by_sr: Dict[int, Decimal] = {}
        if payload.itemDiscounts:
            valid_ids = {it.id for it in q_items}
            valid_srs = {int(it.sr_no or idx) for idx, it in enumerate(q_items, start=1)}
            for d_entry in payload.itemDiscounts:
                disc_val = money(Decimal(str(d_entry.discountAmount or 0)))
                if d_entry.quotationItemId:
                    if d_entry.quotationItemId not in valid_ids:
                        raise ValidationError(f"Unknown quotationItemId '{d_entry.quotationItemId}' in itemDiscounts.")
                    if d_entry.quotationItemId in discount_by_id:
                        raise ValidationError(f"Duplicate discount entry for quotationItemId '{d_entry.quotationItemId}'.")
                    discount_by_id[d_entry.quotationItemId] = disc_val
                elif d_entry.srNo is not None:
                    if d_entry.srNo not in valid_srs:
                        raise ValidationError(f"Unknown srNo '{d_entry.srNo}' in itemDiscounts.")
                    if d_entry.srNo in discount_by_sr:
                        raise ValidationError(f"Duplicate discount entry for srNo '{d_entry.srNo}'.")
                    discount_by_sr[d_entry.srNo] = disc_val

        calc_items = []
        for idx, it in enumerate(q_items, start=1):
            sr_val = int(it.sr_no or idx)
            if it.id in discount_by_id and sr_val in discount_by_sr:
                raise ValidationError(f"Conflicting discount entries supplied for line item {sr_val}.")
            applied_disc = discount_by_id.get(it.id, discount_by_sr.get(sr_val, Decimal("0.00")))
            calc_items.append({
                "sr_no": sr_val,
                "item_type": it.item_type,
                "service_id": it.service_id,
                "package_id": it.package_id,
                "package_version_id": it.package_version_id,
                "parent_item_id": it.parent_item_id,
                "item_code": it.item_code,
                "item_name": it.item_name,
                "description": it.description,
                "billing_unit": it.billing_unit,
                "quantity": it.quantity,
                "unit_price": it.unit_price,
                "discount_amount": applied_disc,
                "notes": it.notes,
            })

        acc = opp.account
        address_snapshot = self._build_address_snapshot(acc, q.selected_address_type)
        self._validate_address_snapshot_complete(address_snapshot)

        inv_service = ProformaInvoiceService(self.db)
        company = inv_service.get_company_settings()

        mismatch_warning = FinancialCalculator.validate_gstin_state_tax_regime(
            address_snapshot=address_snapshot,
            company_gstin=company.gstin,
            tax_type=payload.taxType,
            confirm_state_mismatch=payload.confirmStateMismatch,
        )

        # Calculate totals using existing FinancialCalculator + tax master data (P3-DEC-03)
        calc = FinancialCalculator.calculate_commercial_totals(
            db=self.db,
            items=calc_items,
            tax_type=payload.taxType,
            tax_configuration_id=payload.taxConfigurationId,
            strict_tax_resolution=True,
        )

        currency_code = (q.currency or "INR").strip().upper()
        currency_symbol = get_currency_symbol(self.db, currency_code)

        pi_date = payload.piDate or py_date.today()
        pi_number, fy = inv_service.get_next_pi_number(target_date=pi_date, commit=False)
        company_snapshot = inv_service._build_company_snapshot(company)
        customer_snapshot = inv_service._build_customer_snapshot(acc)
        # Override customer_snapshot address_lines & gstin from selected Billing/Shipping snapshot
        addr_lines = []
        l1 = [p for p in (address_snapshot.get("office_plot_number"), address_snapshot.get("street_address")) if p]
        if l1:
            addr_lines.append(", ".join(l1))
        l2 = [p for p in (address_snapshot.get("city"), address_snapshot.get("state"), address_snapshot.get("pin_code")) if p]
        if l2:
            addr_lines.append(", ".join(l2))
        if address_snapshot.get("country"):
            addr_lines.append(address_snapshot["country"])
        customer_snapshot["address_lines"] = addr_lines
        customer_snapshot["gstin"] = address_snapshot.get("gstin")
        if q.kind_attention_title or q.kind_attention_name:
            customer_snapshot["contact_person"] = f"{q.kind_attention_title or ''} {q.kind_attention_name or ''}".strip()

        terms_list = payload.terms if payload.terms is not None else (
            [t.strip() for t in q.terms_and_conditions.split("\n") if t.strip()]
            if q.terms_and_conditions
            else (company.default_terms or [])
        )
        financial_snapshot = {
            "tax_type": calc.tax_type,
            "tax_configuration_id": calc.tax_configuration_id,
            "tax_configuration_code": calc.tax_configuration_code,
            "cgst_rate": str(calc.cgst_rate),
            "sgst_rate": str(calc.sgst_rate),
            "igst_rate": str(calc.igst_rate),
            "currency": currency_code,
            "currency_symbol": currency_symbol,
            "rounding_mode": "ROUND_HALF_UP",
            "confirm_state_mismatch": bool(payload.confirmStateMismatch),
            "state_mismatch_warning": mismatch_warning,
            "gross_subtotal": str(calc.gross_subtotal),
            "discount_amount": str(calc.total_discount),
            "taxable_subtotal": str(calc.taxable_subtotal),
            "total_tax": str(calc.total_tax),
            "grand_total": str(calc.grand_total),
        }

        pi_id = str(uuid.uuid4())
        pi_rev_id = str(uuid.uuid4())
        now_utc = datetime.now(timezone.utc)
        actor_id = str(actor.id) if getattr(actor, "id", None) else None
        ref_name = q.reference_name or q.title

        if self._is_pg() and self._has_pg_function("fn_activate_quotation"):
            import json
            pi_items_payload = [
                {
                    "id": str(uuid.uuid4()),
                    "sr_no": line["sr_no"],
                    "item_type": line.get("item_type") or "SERVICE",
                    "service_id": line.get("service_id"),
                    "package_id": None,
                    "item_code": line.get("item_code"),
                    "item_name": line["item_name"],
                    "description": line.get("description"),
                    "quantity": str(line["quantity"]),
                    "unit": line.get("unit"),
                    "rate": str(line["rate"]),
                    "amount": str(line["amount"]),
                    "notes": line.get("notes"),
                }
                for line in calc["lines"]
            ]
            self.db.execute(
                text(
                    "SELECT fn_activate_quotation("
                    ":qid, :actor_uid, :emp_id, :actor_name, :role_used, :idem_key, "
                    ":subtotal, :disc, :tax_type, :tax_cfg_id, "
                    ":cgst_r, :cgst_a, :sgst_r, :sgst_a, :igst_r, :igst_a, :tot_tax, :grand_tot, "
                    "CAST(:addr_snap AS JSON), :pi_id, :pi_num, :pi_rev_id, :pi_date, :fy, "
                    "CAST(:comp_snap AS JSON), CAST(:cust_snap AS JSON), CAST(:terms_snap AS JSON), "
                    "CAST(:fin_snap AS JSON), CAST(:items_json AS JSONB), "
                    ":aud_id, :aud_details, :aud_reason, :pi_notes)"
                ),
                {
                    "qid": q.id,
                    "actor_uid": actor_id,
                    "emp_id": getattr(actor, "employee_id", None) or actor_id,
                    "actor_name": getattr(actor, "name", None) or getattr(actor, "username", None),
                    "role_used": getattr(actor, "active_role", None),
                    "idem_key": payload.idempotencyKey,
                    "subtotal": calc.taxable_subtotal,
                    "disc": calc.total_discount,
                    "tax_type": calc.tax_type,
                    "tax_cfg_id": calc.tax_configuration_id,
                    "cgst_r": calc.cgst_rate,
                    "cgst_a": calc.cgst_amount,
                    "sgst_r": calc.sgst_rate,
                    "sgst_a": calc.sgst_amount,
                    "igst_r": calc.igst_rate,
                    "igst_a": calc.igst_amount,
                    "tot_tax": calc.total_tax,
                    "grand_tot": calc.grand_total,
                    "addr_snap": json.dumps(address_snapshot),
                    "pi_id": pi_id,
                    "pi_num": pi_number,
                    "pi_rev_id": pi_rev_id,
                    "pi_date": pi_date,
                    "fy": fy,
                    "comp_snap": json.dumps(company_snapshot),
                    "cust_snap": json.dumps(customer_snapshot),
                    "terms_snap": json.dumps(terms_list),
                    "fin_snap": json.dumps(financial_snapshot),
                    "items_json": json.dumps(pi_items_payload),
                    "aud_id": str(uuid.uuid4()),
                    "aud_details": f"Activated quotation {q.quotation_number} {q.version} and issued PI {pi_number}.",
                    "aud_reason": mismatch_warning,
                    "pi_notes": payload.notes if payload.notes is not None else q.notes,
                },
            )
        else:
            self.db.info["allow_quotation_activation"] = True
            try:
                q.status = "Activated"
                q.is_active = True
                q.subtotal = calc.taxable_subtotal
                q.discount_amount = calc.total_discount
                q.tax_type = calc.tax_type
                q.tax_configuration_id = calc.tax_configuration_id
                q.cgst_amount = calc.cgst_amount
                q.sgst_amount = calc.sgst_amount
                q.igst_amount = calc.igst_amount
                q.total_tax = calc.total_tax
                q.amount = calc.grand_total
                q.address_snapshot = address_snapshot
                q.activated_at = now_utc
                q.activated_by_id = actor_id
                q.activation_idempotency_key = payload.idempotencyKey
                q.updated_at = now_utc
                q.updated_by_id = actor_id

                pi = ProformaInvoice(
                    id=pi_id,
                    pi_number=pi_number,
                    opportunity_id=opp.id,
                    quotation_id=q.id,
                    account_id=opp.account_id,
                    current_revision_number=1,
                    financial_year=fy,
                    status="Issued",
                    is_active=True,
                    lifecycle_origin="ACTIVATION",
                    issued_at=now_utc,
                    created_by_id=actor_id,
                )
                self.db.add(pi)

                pi_rev = ProformaInvoiceRevision(
                    id=pi_rev_id,
                    proforma_invoice_id=pi_id,
                    revision_number=1,
                    pi_number=pi_number,
                    pi_date=pi_date,
                    financial_year=fy,
                    status="Issued",
                    reference_note=ref_name,
                    reference_name=ref_name,
                    kind_attention_title=q.kind_attention_title,
                    kind_attention_name=q.kind_attention_name,
                    address_snapshot=address_snapshot,
                    currency=currency_code,
                    subtotal=calc.taxable_subtotal,
                    discount_amount=calc.total_discount,
                    tax_type=calc.tax_type,
                    tax_configuration_id=calc.tax_configuration_id,
                    cgst_rate=calc.cgst_rate,
                    cgst_amount=calc.cgst_amount,
                    sgst_rate=calc.sgst_rate,
                    sgst_amount=calc.sgst_amount,
                    igst_rate=calc.igst_rate,
                    igst_amount=calc.igst_amount,
                    total_tax=calc.total_tax,
                    grand_total=calc.grand_total,
                    company_snapshot=company_snapshot,
                    customer_snapshot=customer_snapshot,
                    terms_snapshot=terms_list,
                    financial_snapshot=financial_snapshot,
                    notes=payload.notes if payload.notes is not None else q.notes,
                    created_by_id=actor_id,
                )
                self.db.add(pi_rev)

                for line in calc["lines"]:
                    self.db.add(
                        ProformaInvoiceItem(
                            revision_id=pi_rev_id,
                            sr_no=line["sr_no"],
                            item_type=line.get("item_type") or "SERVICE",
                            service_id=line.get("service_id"),
                            item_code=line.get("item_code"),
                            item_name=line["item_name"],
                            description=line.get("description"),
                            quantity=line["quantity"],
                            unit=line.get("unit"),
                            rate=line["rate"],
                            amount=line["amount"],
                            notes=line.get("notes"),
                        )
                    )

                self._emit_audit(
                    actor=actor,
                    action="CRM_QUOTATION_ACTIVATED",
                    entity_type="QUOTATION",
                    record_id=q.id,
                    version_reference=f"{q.quotation_number} {q.version}",
                    reason=mismatch_warning,
                    details=f"Activated quotation {q.quotation_number} {q.version} and issued PI {pi_number}.",
                    request=request,
                    commit=False,
                )
                self.db.flush()
            finally:
                self.db.info.pop("allow_quotation_activation", None)

        # Advance Opportunity stage forward to PI Issued (never downgrade from PI Issued, Supply, Payment, or Dormant)
        if opp.stage in ("Enquiry", "Offer", "Negotiation") and opp.status == "Open":
            record_opportunity_stage_transition(
                db=self.db,
                opp=opp,
                new_stage="PI Issued",
                triggering_event="PI_ISSUED",
                actor=actor,
                remarks=f"Proforma Invoice {pi_number} issued via {q.quotation_number} {q.version}",
                commit=False,
            )

        self._emit_audit(
            actor=actor,
            action="CRM_FINANCIAL_CALCULATED",
            entity_type="QUOTATION",
            record_id=q.id,
            version_reference=f"{q.quotation_number} {q.version}",
            reason=mismatch_warning,
            details=f"Calculated financial totals ({calc.tax_type}) for {q.quotation_number} {q.version}: grandTotal={calc.grand_total} {currency_code}.",
            request=request,
            commit=False,
        )
        self._emit_audit(
            actor=actor,
            action="CRM_PROFORMA_INVOICE_CREATED",
            entity_type="PROFORMA_INVOICE",
            record_id=pi_id,
            version_reference=pi_number,
            details=f"Issued Proforma Invoice {pi_number} from {q.quotation_number} {q.version}.",
            request=request,
            commit=False,
        )
        self._emit_audit(
            actor=actor,
            action="CRM_PI_SNAPSHOT_CREATED",
            entity_type="PROFORMA_INVOICE",
            record_id=pi_id,
            version_reference=pi_number,
            details=f"Froze immutable address and financial snapshots for {pi_number}.",
            request=request,
            commit=False,
        )

        self.db.commit()
        self.db.expire_all()
        detail = self.get_quotation_detail(q.id)
        detail["idempotentReplay"] = False
        detail["proformaInvoiceId"] = pi_id
        detail["piNumber"] = pi_number
        return detail
