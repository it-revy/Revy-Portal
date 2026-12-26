import json
from decimal import Decimal, ROUND_HALF_UP
from typing import Any, Dict, List, Optional
from fastapi import Request
from sqlalchemy import or_
from sqlalchemy.orm import Session, joinedload

from app.audit.service import AuditService
from app.core.exceptions import NotFoundError, ValidationError
from app.crm.catalogue_model import Currency, Service
from app.crm.model import Opportunity
from app.crm.quotation_model import PriceList, PriceListItem
from app.crm.opportunity_item_model import OpportunityItem
from app.crm.opportunity_item_schema import OpportunityItemCreate, OpportunityItemUpdate


class OpportunityItemService:
    """
    Independent service layer for Opportunity Items.
    Operates strictly on crm_opportunity_items, completely separate from Quotation Items.
    """

    def __init__(self, db: Session):
        self.db = db
        self.audit_service = AuditService(db)

    def _resolve_opportunity(self, opp_id: str) -> Opportunity:
        opp = (
            self.db.query(Opportunity)
            .filter(or_(Opportunity.id == opp_id, Opportunity.opportunity_id == opp_id))
            .first()
        )
        if not opp:
            raise NotFoundError(f"Opportunity '{opp_id}' not found.")
        return opp

    def _resolve_active_service(self, service_id: str) -> Service:
        svc = (
            self.db.query(Service)
            .options(joinedload(Service.billing_unit))
            .filter(Service.id == service_id)
            .first()
        )
        if not svc or svc.is_deleted:
            raise NotFoundError(f"Service '{service_id}' not found.")
        if not svc.is_active:
            raise ValidationError(f"Service '{svc.name}' is inactive and cannot be selected.")
        return svc

    def _resolve_item_pricing(self, opp: Opportunity, svc: Service, quantity: int):
        currency_code = (opp.currency or "INR").strip().upper()
        if opp.price_list_id:
            pl = self.db.query(PriceList).filter(PriceList.id == opp.price_list_id).first()
            if not pl or not pl.is_active:
                raise ValidationError("Selected Opportunity Price List is inactive or not found.")
            pl_item = (
                self.db.query(PriceListItem)
                .filter(
                    PriceListItem.price_list_id == pl.id,
                    PriceListItem.service_id == svc.id,
                    PriceListItem.is_active.is_(True),
                )
                .first()
            )
            if not pl_item:
                raise ValidationError(
                    f"Service '{svc.name}' is not included in the selected Price List '{pl.name}'."
                )
            unit_price = Decimal(str(pl_item.rate or 0))
            currency_code = (pl.currency or currency_code).strip().upper()
        else:
            unit_price = Decimal(str(svc.standard_price or 0))
        total_price = (Decimal(quantity) * unit_price).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
        return unit_price, total_price, currency_code

    def _serialize_item(self, item: OpportunityItem) -> Dict[str, Any]:
        svc = item.service
        unit_label = None
        if svc and svc.billing_unit:
            unit_label = svc.billing_unit.name or svc.billing_unit.code
        curr_code = (getattr(item, "currency", None) or "INR").strip().upper()
        curr_row = self.db.query(Currency).filter(Currency.code == curr_code).first()
        curr_symbol = (
            curr_row.symbol
            if curr_row
            else {"INR": "₹", "USD": "$", "EUR": "€", "GBP": "£"}.get(curr_code, "")
        )
        return {
            "id": item.id,
            "opportunity_id": item.opportunity_id,
            "service_id": item.service_id,
            "service_name": svc.name if svc else "",
            "service_code": svc.service_code if svc else "",
            "billing_unit": unit_label,
            "quantity": int(item.quantity) if item.quantity is not None else 0,
            "unit_price": item.unit_price if item.unit_price is not None else Decimal("0.00"),
            "total_price": item.total_price if item.total_price is not None else Decimal("0.00"),
            "currency": curr_code,
            "currency_symbol": curr_symbol,
            "description": item.description,
            "created_at": item.created_at,
            "updated_at": item.updated_at,
            "created_by_id": item.created_by_id,
            "updated_by_id": item.updated_by_id,
        }

    def list_items(self, opp_id: str) -> List[Dict[str, Any]]:
        opp = self._resolve_opportunity(opp_id)
        rows = (
            self.db.query(OpportunityItem)
            .options(joinedload(OpportunityItem.service).joinedload(Service.billing_unit))
            .filter(OpportunityItem.opportunity_id == opp.id)
            .order_by(OpportunityItem.created_at.asc())
            .all()
        )
        return [self._serialize_item(r) for r in rows]

    def add_item(
        self,
        actor: Any,
        opp_id: str,
        payload: OpportunityItemCreate,
        request: Optional[Request] = None,
    ) -> Dict[str, Any]:
        opp = self._resolve_opportunity(opp_id)
        svc = self._resolve_active_service(payload.service_id)

        actor_id = str(getattr(actor, "id", "")) if getattr(actor, "id", None) else None
        clean_desc = payload.description.strip() if payload.description and payload.description.strip() else None
        unit_price, total_price, currency_code = self._resolve_item_pricing(opp, svc, payload.quantity)

        item = OpportunityItem(
            opportunity_id=opp.id,
            service_id=svc.id,
            quantity=payload.quantity,
            unit_price=unit_price,
            total_price=total_price,
            currency=currency_code,
            description=clean_desc,
            created_by_id=actor_id,
            updated_by_id=actor_id,
        )
        self.db.add(item)
        self.db.flush()

        self.audit_service.log(
            action="CRM_OPPORTUNITY_ITEM_CREATED",
            request=request,
            target_info={
                "recordId": item.id,
                "opportunity_id": opp.id,
                "details": json.dumps({
                    "opportunity_id": opp.id,
                    "service_id": svc.id,
                    "service_code": svc.service_code,
                    "quantity": str(payload.quantity),
                }),
            },
            after_state={
                "id": item.id,
                "opportunity_id": opp.id,
                "service_id": svc.id,
                "quantity": str(payload.quantity),
                "description": clean_desc,
            },
            actor_user_id=actor_id,
            performed_by_employee_id=getattr(actor, "employee_id", None),
            performed_by_name=getattr(actor, "name", None),
            role_used=getattr(actor, "active_role", None),
            entity_type="OPPORTUNITY_ITEM",
            commit=False,
        )
        self.db.commit()

        saved = (
            self.db.query(OpportunityItem)
            .options(joinedload(OpportunityItem.service).joinedload(Service.billing_unit))
            .filter(OpportunityItem.id == item.id)
            .first()
        )
        return self._serialize_item(saved)

    def update_item(
        self,
        actor: Any,
        opp_id: str,
        item_id: str,
        payload: OpportunityItemUpdate,
        request: Optional[Request] = None,
    ) -> Dict[str, Any]:
        opp = self._resolve_opportunity(opp_id)
        item = (
            self.db.query(OpportunityItem)
            .options(joinedload(OpportunityItem.service).joinedload(Service.billing_unit))
            .filter(OpportunityItem.id == item_id, OpportunityItem.opportunity_id == opp.id)
            .first()
        )
        if not item:
            raise NotFoundError(f"Opportunity item '{item_id}' not found for opportunity '{opp_id}'.")

        before = {"quantity": str(item.quantity), "description": item.description}
        if payload.quantity is not None:
            item.quantity = payload.quantity
            unit_price = Decimal(str(item.unit_price or 0))
            item.total_price = (Decimal(payload.quantity) * unit_price).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
        if payload.description is not None:
            item.description = payload.description.strip() if payload.description.strip() else None

        actor_id = str(getattr(actor, "id", "")) if getattr(actor, "id", None) else None
        item.updated_by_id = actor_id
        self.db.flush()

        self.audit_service.log(
            action="CRM_OPPORTUNITY_ITEM_UPDATED",
            request=request,
            target_info={"recordId": item.id, "opportunity_id": opp.id},
            before_state=before,
            after_state={"quantity": str(item.quantity), "description": item.description},
            actor_user_id=actor_id,
            performed_by_employee_id=getattr(actor, "employee_id", None),
            performed_by_name=getattr(actor, "name", None),
            role_used=getattr(actor, "active_role", None),
            entity_type="OPPORTUNITY_ITEM",
            commit=False,
        )
        self.db.commit()
        self.db.refresh(item)
        return self._serialize_item(item)

    def delete_item(
        self,
        actor: Any,
        opp_id: str,
        item_id: str,
        request: Optional[Request] = None,
    ) -> None:
        opp = self._resolve_opportunity(opp_id)
        item = (
            self.db.query(OpportunityItem)
            .filter(OpportunityItem.id == item_id, OpportunityItem.opportunity_id == opp.id)
            .first()
        )
        if not item:
            raise NotFoundError(f"Opportunity item '{item_id}' not found for opportunity '{opp_id}'.")

        actor_id = str(getattr(actor, "id", "")) if getattr(actor, "id", None) else None
        before = {
            "id": item.id,
            "opportunity_id": item.opportunity_id,
            "service_id": item.service_id,
            "quantity": str(item.quantity),
        }
        self.db.delete(item)
        self.audit_service.log(
            action="CRM_OPPORTUNITY_ITEM_DELETED",
            request=request,
            target_info={"recordId": item_id, "opportunity_id": opp.id},
            before_state=before,
            actor_user_id=actor_id,
            performed_by_employee_id=getattr(actor, "employee_id", None),
            performed_by_name=getattr(actor, "name", None),
            role_used=getattr(actor, "active_role", None),
            entity_type="OPPORTUNITY_ITEM",
            commit=False,
        )
        self.db.commit()
