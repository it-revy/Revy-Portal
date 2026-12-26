from datetime import date
from decimal import Decimal, ROUND_HALF_UP
from typing import Any, Dict, List, Optional
from sqlalchemy import or_
from sqlalchemy.orm import Session, joinedload

from app.crm.model import Opportunity, Account, CrmSequence
from app.crm.catalogue_model import Currency, Service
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

    def _next_price_list_id(self) -> str:
        entity_key = "PRICE_LIST_MASTER"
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
        return f"PL-{seq.current_value:04d}"

    def _resolve_currency(self, currency_code: Optional[str], currency_id: Optional[str] = None):
        has_currencies = self.db.query(Currency.id).first() is not None
        if not has_currencies:
            code = (currency_code or "INR").strip().upper()
            return None, code, {"INR": "₹", "USD": "$", "EUR": "€", "GBP": "£"}.get(code, "")
        if currency_id:
            curr = self.db.query(Currency).filter(Currency.id == currency_id).first()
        else:
            code = (currency_code or "INR").strip().upper()
            curr = self.db.query(Currency).filter(Currency.code == code).first()
        if not curr:
            raise ValueError(f"Currency '{currency_code or currency_id}' does not exist in Currency Master.")
        if not curr.is_active:
            raise ValueError(f"Currency '{curr.code}' is inactive in Currency Master.")
        return curr, curr.code, curr.symbol

    def _validate_price_list_dates(
        self,
        start_date: Optional[date],
        end_date: Optional[date],
        currency_code: str,
        is_active: bool,
        exclude_id: Optional[str] = None,
    ) -> None:
        if start_date and end_date and end_date < start_date:
            raise ValueError("End Date cannot be earlier than Start Date.")
        if not is_active or (start_date is None and end_date is None):
            return
        query = self.db.query(PriceList).filter(
            PriceList.is_active.is_(True),
            PriceList.currency == currency_code,
        )
        if exclude_id:
            query = query.filter(PriceList.id != exclude_id)
        for existing in query.all():
            if start_date and end_date and existing.start_date and existing.end_date:
                if existing.start_date <= end_date and start_date <= existing.end_date:
                    raise ValueError(
                        f"Validity period overlaps with active Price List '{existing.name}' "
                        f"({existing.start_date} to {existing.end_date}) for currency {currency_code}."
                    )

    # ------------------------------------------------------------------
    # PRICE LIST MASTER
    # ------------------------------------------------------------------

    def list_price_lists(
        self,
        active_only: bool = False,
        currency: Optional[str] = None,
        valid_on: Optional[date] = None,
    ) -> List[Dict[str, Any]]:
        query = (
            self.db.query(PriceList)
            .options(
                joinedload(PriceList.items).joinedload(PriceListItem.service).joinedload(Service.billing_unit),
                joinedload(PriceList.currency_rel),
                joinedload(PriceList.created_by),
            )
            .order_by(PriceList.start_date.desc().nullslast(), PriceList.name.asc())
        )
        if active_only:
            query = query.filter(PriceList.is_active.is_(True))
        if currency and currency.strip():
            query = query.filter(PriceList.currency == currency.strip().upper())
        if valid_on is not None:
            query = query.filter(
                or_(PriceList.start_date.is_(None), PriceList.start_date <= valid_on),
                or_(PriceList.end_date.is_(None), PriceList.end_date >= valid_on),
            )
        return [self._serialize_price_list(pl) for pl in query.all()]

    def get_price_list(self, price_list_id: str) -> Dict[str, Any]:
        pl = (
            self.db.query(PriceList)
            .options(
                joinedload(PriceList.items).joinedload(PriceListItem.service).joinedload(Service.billing_unit),
                joinedload(PriceList.currency_rel),
                joinedload(PriceList.created_by),
            )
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

        curr_obj, curr_code, _ = self._resolve_currency(payload.currency, payload.currency_id)
        self._validate_price_list_dates(payload.start_date, payload.end_date, curr_code, payload.is_active)

        pl = PriceList(
            price_list_id=self._next_price_list_id(),
            name=name,
            start_date=payload.start_date,
            end_date=payload.end_date,
            currency_id=curr_obj.id if curr_obj else None,
            currency=curr_code,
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

        next_start = payload.start_date if "start_date" in payload.model_fields_set else pl.start_date
        next_end = payload.end_date if "end_date" in payload.model_fields_set else pl.end_date
        next_active = payload.is_active if payload.is_active is not None else pl.is_active

        if payload.currency is not None or payload.currency_id is not None:
            curr_obj, curr_code, _ = self._resolve_currency(payload.currency or pl.currency, payload.currency_id)
            pl.currency_id = curr_obj.id if curr_obj else None
            pl.currency = curr_code

        self._validate_price_list_dates(next_start, next_end, pl.currency, next_active, exclude_id=pl.id)
        pl.start_date = next_start
        pl.end_date = next_end
        pl.is_active = next_active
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
                    description=item.description.strip() if getattr(item, "description", None) else None,
                    is_active=item.is_active,
                )
            )

    def _serialize_price_list(self, pl: PriceList) -> Dict[str, Any]:
        curr_code = (pl.currency or "INR").strip().upper()
        curr_symbol = (
            pl.currency_rel.symbol
            if getattr(pl, "currency_rel", None)
            else {"INR": "₹", "USD": "$", "EUR": "€", "GBP": "£"}.get(curr_code, "")
        )
        return {
            "id": pl.id,
            "price_list_id": pl.price_list_id,
            "name": pl.name,
            "start_date": pl.start_date,
            "end_date": pl.end_date,
            "currency_id": pl.currency_id,
            "currency": curr_code,
            "currency_symbol": curr_symbol,
            "is_active": pl.is_active,
            "created_by_id": pl.created_by_id,
            "created_by_name": pl.created_by.name if getattr(pl, "created_by", None) else None,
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
                    "billing_unit": (
                        (it.service.billing_unit.name or it.service.billing_unit.code)
                        if (it.service and getattr(it.service, "billing_unit", None))
                        else None
                    ),
                    "description": it.description,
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

        acc = None
        account_id = payload.account_id or opp.account_id
        if account_id:
            acc = self.db.query(Account).filter(Account.id == account_id).first()
            if not acc:
                raise ValueError("Referenced Account not found.")

        inherited_currency = (
            (acc.currency if acc and acc.currency else None)
            or opp.currency
            or "INR"
        ).strip().upper()

        has_currencies = self.db.query(Currency.id).first() is not None
        if has_currencies:
            curr_row = self.db.query(Currency).filter(Currency.code == inherited_currency).first()
            if not curr_row:
                raise ValueError(f"Currency '{inherited_currency}' does not exist in Currency Master.")
            if not curr_row.is_active:
                raise ValueError(f"Currency '{inherited_currency}' is inactive in Currency Master.")

        price_list = None
        currency = inherited_currency
        effective_price_list_id = payload.price_list_id or opp.price_list_id
        if effective_price_list_id:
            price_list = (
                self.db.query(PriceList)
                .options(joinedload(PriceList.items))
                .filter(PriceList.id == effective_price_list_id)
                .first()
            )
            if not price_list:
                raise ValueError("Selected Price List not found.")
            if price_list.currency and price_list.currency.strip().upper() != inherited_currency:
                raise ValueError(
                    f"Selected Price List currency ({price_list.currency}) does not match "
                    f"Account/Opportunity currency ({inherited_currency})."
                )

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
        curr_code = (q.currency or "INR").strip().upper()
        curr_row = self.db.query(Currency).filter(Currency.code == curr_code).first()
        curr_symbol = (
            curr_row.symbol
            if curr_row
            else {"INR": "₹", "USD": "$", "EUR": "€", "GBP": "£"}.get(curr_code, "")
        )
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
            "currency": curr_code,
            "currency_symbol": curr_symbol,
            "status": "Active",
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
