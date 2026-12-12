from decimal import Decimal, ROUND_HALF_UP
from typing import Any, Dict, List, Optional
from sqlalchemy.orm import Session, joinedload

from app.crm.model import Opportunity, Account, CrmSequence
from app.crm.catalogue_model import Service
from app.crm.quotation_model import PriceList, PriceListItem, Quotation, QuotationItem
from app.crm.quotation_schema import (
    PriceListCreate,
    PriceListUpdate,
    QuotationCreate,
    QuotationUpdate,
)


def _quantize_2(val: Decimal) -> Decimal:
    return val.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


class QuotationManagementService:
    """
    Service layer for independent CRM Quotation records and Price List Master.
    """

    def __init__(self, db: Session):
        self.db = db

    def _next_quotation_id(self) -> str:
        entity_key = "QUOTATION_MGMT"
        seq = (
            self.db.query(CrmSequence)
            .filter(CrmSequence.entity_name == entity_key)
            .with_for_update()
            .first()
        )
        if not seq:
            seq = CrmSequence(entity_name=entity_key, current_value=0)
            self.db.add(seq)
            self.db.flush()
        seq.current_value += 1
        self.db.flush()
        return f"QT-{seq.current_value:04d}"

    # ------------------------------------------------------------------
    # PRICE LIST MASTER
    # ------------------------------------------------------------------

    def list_price_lists(self, active_only: bool = False) -> List[Dict[str, Any]]:
        query = (
            self.db.query(PriceList)
            .options(joinedload(PriceList.items).joinedload(PriceListItem.service))
            .order_by(PriceList.name.asc())
        )
        if active_only:
            query = query.filter(PriceList.is_active.is_(True))
        return [self._serialize_price_list(pl) for pl in query.all()]

    def get_price_list(self, price_list_id: str) -> Dict[str, Any]:
        pl = (
            self.db.query(PriceList)
            .options(joinedload(PriceList.items).joinedload(PriceListItem.service))
            .filter(PriceList.id == price_list_id)
            .first()
        )
        if not pl:
            raise ValueError("Price list not found.")
        return self._serialize_price_list(pl)

    def create_price_list(self, payload: PriceListCreate, actor_id: Optional[str]) -> Dict[str, Any]:
        name = payload.name.strip()
        if self.db.query(PriceList).filter(PriceList.name == name).first():
            raise ValueError(f"Price list '{name}' already exists.")

        pl = PriceList(
            name=name,
            currency=payload.currency.strip().upper(),
            is_active=payload.is_active,
            created_by_id=actor_id,
            updated_by_id=actor_id,
        )
        self.db.add(pl)
        self.db.flush()

        self._replace_price_list_items(pl, payload.items)
        self.db.commit()
        return self.get_price_list(pl.id)

    def update_price_list(self, price_list_id: str, payload: PriceListUpdate, actor_id: Optional[str]) -> Dict[str, Any]:
        pl = self.db.query(PriceList).filter(PriceList.id == price_list_id).first()
        if not pl:
            raise ValueError("Price list not found.")

        if payload.name is not None:
            new_name = payload.name.strip()
            existing = self.db.query(PriceList).filter(PriceList.name == new_name, PriceList.id != price_list_id).first()
            if existing:
                raise ValueError(f"Price list '{new_name}' already exists.")
            pl.name = new_name
        if payload.currency is not None:
            pl.currency = payload.currency.strip().upper()
        if payload.is_active is not None:
            pl.is_active = payload.is_active
        pl.updated_by_id = actor_id

        if payload.items is not None:
            self._replace_price_list_items(pl, payload.items)

        self.db.commit()
        return self.get_price_list(pl.id)

    def _replace_price_list_items(self, pl: PriceList, items: List[Any]) -> None:
        self.db.query(PriceListItem).filter(PriceListItem.price_list_id == pl.id).delete()
        seen_services = set()
        for item in items:
            if item.service_id in seen_services:
                raise ValueError("Duplicate service in price list.")
            svc = self.db.query(Service).filter(Service.id == item.service_id, Service.is_deleted.is_(False)).first()
            if not svc:
                raise ValueError(f"Service '{item.service_id}' not found.")
            seen_services.add(item.service_id)
            self.db.add(
                PriceListItem(
                    price_list_id=pl.id,
                    service_id=item.service_id,
                    rate=item.rate,
                    is_active=item.is_active,
                )
            )

    def _serialize_price_list(self, pl: PriceList) -> Dict[str, Any]:
        return {
            "id": pl.id,
            "name": pl.name,
            "currency": pl.currency,
            "is_active": pl.is_active,
            "created_at": pl.created_at,
            "updated_at": pl.updated_at,
            "items": [
                {
                    "id": it.id,
                    "price_list_id": it.price_list_id,
                    "service_id": it.service_id,
                    "service_code": it.service.service_code if it.service else None,
                    "service_name": it.service.name if it.service else None,
                    "service_description": it.service.description if it.service else None,
                    "rate": it.rate,
                    "is_active": it.is_active,
                }
                for it in (pl.items or [])
            ],
        }

    # ------------------------------------------------------------------
    # QUOTATIONS
    # ------------------------------------------------------------------

    def list_quotations(
        self,
        search: Optional[str] = None,
        opportunity_id: Optional[str] = None,
        limit: int = 20,
        offset: int = 0,
    ) -> Dict[str, Any]:
        query = self.db.query(Quotation).options(
            joinedload(Quotation.opportunity),
            joinedload(Quotation.account),
            joinedload(Quotation.price_list),
            joinedload(Quotation.items),
        )
        if opportunity_id:
            query = query.filter(Quotation.opportunity_id == opportunity_id)
        if search and search.strip():
            term = f"%{search.strip()}%"
            query = query.outerjoin(Opportunity, Quotation.opportunity_id == Opportunity.id).outerjoin(
                Account, Quotation.account_id == Account.id
            ).filter(
                (Quotation.quotation_id.ilike(term))
                | (Quotation.title.ilike(term))
                | (Opportunity.opportunity_id.ilike(term))
                | (Opportunity.name.ilike(term))
                | (Account.name.ilike(term))
            )

        total = query.count()
        rows = query.order_by(Quotation.created_at.desc()).offset(offset).limit(limit).all()
        return {
            "success": True,
            "quotations": [self._serialize_quotation(q) for q in rows],
            "total": total,
        }

    def get_quotation(self, quotation_id: str) -> Dict[str, Any]:
        q = (
            self.db.query(Quotation)
            .options(
                joinedload(Quotation.opportunity),
                joinedload(Quotation.account),
                joinedload(Quotation.price_list),
                joinedload(Quotation.items),
            )
            .filter(Quotation.id == quotation_id)
            .first()
        )
        if not q:
            raise ValueError("Quotation not found.")
        return self._serialize_quotation(q)

    def create_quotation(self, payload: QuotationCreate, actor_id: Optional[str]) -> Dict[str, Any]:
        opp = self.db.query(Opportunity).filter(Opportunity.id == payload.opportunity_id).first()
        if not opp:
            raise ValueError("Referenced Opportunity not found.")

        account_id = payload.account_id or opp.account_id
        if account_id:
            acc = self.db.query(Account).filter(Account.id == account_id).first()
            if not acc:
                raise ValueError("Referenced Account not found.")

        price_list = None
        currency = opp.currency or "INR"
        if payload.price_list_id:
            price_list = (
                self.db.query(PriceList)
                .options(joinedload(PriceList.items))
                .filter(PriceList.id == payload.price_list_id)
                .first()
            )
            if not price_list:
                raise ValueError("Selected Price List not found.")
            currency = price_list.currency

        quotation_code = self._next_quotation_id()
        q = Quotation(
            quotation_id=quotation_code,
            opportunity_id=opp.id,
            account_id=account_id,
            price_list_id=price_list.id if price_list else None,
            currency=currency,
            title=payload.title.strip() if payload.title else None,
            notes=payload.notes,
            total_amount=Decimal("0.00"),
            created_by_id=actor_id,
            updated_by_id=actor_id,
        )
        self.db.add(q)
        self.db.flush()

        total_amount = self._replace_quotation_items(q, payload.items, price_list)
        q.total_amount = total_amount
        self.db.commit()
        return self.get_quotation(q.id)

    def update_quotation(self, quotation_id: str, payload: QuotationUpdate, actor_id: Optional[str]) -> Dict[str, Any]:
        q = self.db.query(Quotation).filter(Quotation.id == quotation_id).first()
        if not q:
            raise ValueError("Quotation not found.")

        if payload.opportunity_id is not None:
            opp = self.db.query(Opportunity).filter(Opportunity.id == payload.opportunity_id).first()
            if not opp:
                raise ValueError("Referenced Opportunity not found.")
            q.opportunity_id = opp.id
            if payload.account_id is None and not q.account_id:
                q.account_id = opp.account_id

        if payload.account_id is not None:
            if payload.account_id:
                acc = self.db.query(Account).filter(Account.id == payload.account_id).first()
                if not acc:
                    raise ValueError("Referenced Account not found.")
            q.account_id = payload.account_id or None

        price_list = None
        if payload.price_list_id is not None:
            if payload.price_list_id:
                price_list = (
                    self.db.query(PriceList)
                    .options(joinedload(PriceList.items))
                    .filter(PriceList.id == payload.price_list_id)
                    .first()
                )
                if not price_list:
                    raise ValueError("Selected Price List not found.")
                q.price_list_id = price_list.id
                q.currency = price_list.currency
            else:
                q.price_list_id = None
        elif q.price_list_id:
            price_list = (
                self.db.query(PriceList)
                .options(joinedload(PriceList.items))
                .filter(PriceList.id == q.price_list_id)
                .first()
            )

        if payload.title is not None:
            q.title = payload.title.strip() if payload.title else None
        if payload.notes is not None:
            q.notes = payload.notes
        q.updated_by_id = actor_id

        if payload.items is not None:
            q.total_amount = self._replace_quotation_items(q, payload.items, price_list)

        self.db.commit()
        return self.get_quotation(q.id)

    def _replace_quotation_items(
        self,
        quotation: Quotation,
        items: List[Any],
        price_list: Optional[PriceList],
    ) -> Decimal:
        self.db.query(QuotationItem).filter(QuotationItem.quotation_id == quotation.id).delete()
        price_map: Dict[str, Decimal] = {}
        if price_list:
            for pli in price_list.items:
                if pli.is_active:
                    price_map[pli.service_id] = Decimal(str(pli.rate))

        grand_total = Decimal("0.00")
        for idx, item in enumerate(items):
            svc = self.db.query(Service).filter(Service.id == item.service_id, Service.is_deleted.is_(False)).first()
            if not svc:
                raise ValueError(f"Service '{item.service_id}' not found.")

            if price_list:
                if svc.id not in price_map:
                    raise ValueError(f"Service '{svc.name}' is not in the selected Price List '{price_list.name}'.")
                rate = price_map[svc.id]
            elif item.rate is not None:
                rate = Decimal(str(item.rate))
            else:
                rate = Decimal(str(svc.standard_price or 0))

            qty = Decimal(str(item.quantity))
            line_total = _quantize_2(qty * rate)
            grand_total += line_total

            self.db.add(
                QuotationItem(
                    quotation_id=quotation.id,
                    service_id=svc.id,
                    service_name=svc.name,
                    description=item.description if item.description is not None else svc.description,
                    quantity=qty,
                    rate=rate,
                    total_amount=line_total,
                    sort_order=item.sort_order if item.sort_order else idx,
                )
            )
        return _quantize_2(grand_total)

    def _serialize_quotation(self, q: Quotation) -> Dict[str, Any]:
        return {
            "id": q.id,
            "quotation_id": q.quotation_id,
            "opportunity_id": q.opportunity_id,
            "opportunity_code": q.opportunity.opportunity_id if q.opportunity else None,
            "opportunity_name": q.opportunity.name if q.opportunity else None,
            "account_id": q.account_id,
            "account_name": q.account.name if q.account else None,
            "price_list_id": q.price_list_id,
            "price_list_name": q.price_list.name if q.price_list else None,
            "currency": q.currency,
            "title": q.title,
            "notes": q.notes,
            "total_amount": q.total_amount,
            "items": [
                {
                    "id": it.id,
                    "quotation_id": it.quotation_id,
                    "service_id": it.service_id,
                    "service_name": it.service_name,
                    "description": it.description,
                    "quantity": it.quantity,
                    "rate": it.rate,
                    "total_amount": it.total_amount,
                    "sort_order": it.sort_order,
                }
                for it in (q.items or [])
            ],
            "created_at": q.created_at,
            "updated_at": q.updated_at,
        }
