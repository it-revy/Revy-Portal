from datetime import date
from typing import Optional
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.dependencies import require_permission
from app.crm.permissions import require_crm_read, require_crm_quotation_write
from app.crm.quotation_schema import (
    PriceListCreate,
    PriceListUpdate,
    PriceListResponse,
    QuotationCreate,
    QuotationUpdate,
    QuotationResponse,
)
from app.crm.quotation_service import QuotationManagementService
from app.users.model import User

router = APIRouter(prefix="/crm/quotation-management", tags=["CRM Quotation Management & Price Lists"])


# =========================================================================
# PRICE LIST MASTER ENDPOINTS
# =========================================================================

@router.get("/price-lists")
def list_price_lists(
    active_only: bool = Query(default=False),
    currency: Optional[str] = Query(default=None),
    valid_on: Optional[date] = Query(default=None),
    db: Session = Depends(get_db),
    current_user: User = Depends(require_crm_read),
):
    svc = QuotationManagementService(db)
    return {"success": True, "price_lists": svc.list_price_lists(active_only=active_only, currency=currency, valid_on=valid_on)}


@router.get("/price-lists/{price_list_id}")
def get_price_list(
    price_list_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_crm_read),
):
    svc = QuotationManagementService(db)
    try:
        return {"success": True, "price_list": svc.get_price_list(price_list_id)}
    except ValueError as ve:
        raise HTTPException(status_code=404, detail=str(ve))


@router.post("/price-lists")
def create_price_list(
    payload: PriceListCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permission("crm.catalogue.manage")),
):
    svc = QuotationManagementService(db)
    try:
        pl = svc.create_price_list(payload, getattr(current_user, "id", None))
        return {"success": True, "price_list": pl}
    except ValueError as ve:
        raise HTTPException(status_code=400, detail=str(ve))


@router.put("/price-lists/{price_list_id}")
def update_price_list(
    price_list_id: str,
    payload: PriceListUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permission("crm.catalogue.manage")),
):
    svc = QuotationManagementService(db)
    try:
        pl = svc.update_price_list(price_list_id, payload, getattr(current_user, "id", None))
        return {"success": True, "price_list": pl}
    except ValueError as ve:
        msg = str(ve)
        status_code = 404 if "not found" in msg.lower() else 400
        raise HTTPException(status_code=status_code, detail=msg)


# =========================================================================
# DEDICATED QUOTATION MANAGEMENT ENDPOINTS
# =========================================================================

@router.get("/quotations")
def list_quotations(
    search: Optional[str] = Query(default=None),
    opportunity_id: Optional[str] = Query(default=None),
    limit: int = Query(default=20, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
    current_user: User = Depends(require_crm_read),
):
    svc = QuotationManagementService(db)
    return svc.list_quotations(search=search, opportunity_id=opportunity_id, limit=limit, offset=offset)


@router.get("/quotations/{quotation_id}")
def get_quotation(
    quotation_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_crm_read),
):
    svc = QuotationManagementService(db)
    try:
        return {"success": True, "quotation": svc.get_quotation(quotation_id)}
    except ValueError as ve:
        raise HTTPException(status_code=404, detail=str(ve))


@router.post("/quotations")
def create_quotation(
    payload: QuotationCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_crm_quotation_write),
):
    svc = QuotationManagementService(db)
    try:
        q = svc.create_quotation(payload, getattr(current_user, "id", None))
        return {"success": True, "quotation": q}
    except ValueError as ve:
        raise HTTPException(status_code=400, detail=str(ve))


@router.put("/quotations/{quotation_id}")
def update_quotation(
    quotation_id: str,
    payload: QuotationUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_crm_quotation_write),
):
    svc = QuotationManagementService(db)
    try:
        q = svc.update_quotation(quotation_id, payload, getattr(current_user, "id", None))
        return {"success": True, "quotation": q}
    except ValueError as ve:
        msg = str(ve)
        status_code = 404 if "not found" in msg.lower() else 400
        raise HTTPException(status_code=status_code, detail=msg)
