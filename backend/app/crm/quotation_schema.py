from datetime import date, datetime
from decimal import Decimal
from typing import List, Optional
from pydantic import BaseModel, ConfigDict, Field


# =========================================================================
# PRICE LIST SCHEMAS
# =========================================================================

class PriceListItemInput(BaseModel):
    service_id: str
    rate: Decimal = Field(ge=0)
    description: Optional[str] = None
    is_active: bool = True


class PriceListItemResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    price_list_id: str
    service_id: str
    service_code: Optional[str] = None
    service_name: Optional[str] = None
    service_description: Optional[str] = None
    billing_unit: Optional[str] = None
    description: Optional[str] = None
    rate: Decimal
    is_active: bool


class PriceListCreate(BaseModel):
    name: str = Field(min_length=1, max_length=255)
    start_date: Optional[date] = None
    end_date: Optional[date] = None
    currency_id: Optional[str] = None
    currency: str = Field(default="INR", min_length=1, max_length=10)
    is_active: bool = True
    items: List[PriceListItemInput] = Field(default_factory=list)


class PriceListUpdate(BaseModel):
    name: Optional[str] = Field(default=None, min_length=1, max_length=255)
    start_date: Optional[date] = None
    end_date: Optional[date] = None
    currency_id: Optional[str] = None
    currency: Optional[str] = Field(default=None, min_length=1, max_length=10)
    is_active: Optional[bool] = None
    items: Optional[List[PriceListItemInput]] = None


class PriceListResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    price_list_id: Optional[str] = None
    name: str
    start_date: Optional[date] = None
    end_date: Optional[date] = None
    currency_id: Optional[str] = None
    currency: str
    currency_symbol: Optional[str] = None
    is_active: bool
    created_by_id: Optional[str] = None
    created_by_name: Optional[str] = None
    items: List[PriceListItemResponse] = Field(default_factory=list)
    created_at: datetime
    updated_at: datetime


# =========================================================================
# QUOTATION SCHEMAS
# =========================================================================

class QuotationItemInput(BaseModel):
    service_id: str
    description: Optional[str] = None
    quantity: Decimal = Field(gt=0)
    rate: Optional[Decimal] = Field(default=None, ge=0)
    sort_order: int = 0


class QuotationItemResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    quotation_id: str
    service_id: str
    service_name: str
    description: Optional[str] = None
    quantity: Decimal
    rate: Decimal
    total_amount: Decimal
    sort_order: int


class QuotationCreate(BaseModel):
    opportunity_id: str
    account_id: Optional[str] = None
    price_list_id: Optional[str] = None
    title: Optional[str] = Field(default=None, max_length=255)
    notes: Optional[str] = None
    items: List[QuotationItemInput] = Field(default_factory=list)


class QuotationUpdate(BaseModel):
    opportunity_id: Optional[str] = None
    account_id: Optional[str] = None
    price_list_id: Optional[str] = None
    title: Optional[str] = Field(default=None, max_length=255)
    notes: Optional[str] = None
    items: Optional[List[QuotationItemInput]] = None


class QuotationResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    quotation_id: str
    opportunity_id: str
    opportunity_code: Optional[str] = None
    opportunity_name: Optional[str] = None
    account_id: Optional[str] = None
    account_name: Optional[str] = None
    price_list_id: Optional[str] = None
    price_list_name: Optional[str] = None
    currency: str
    title: Optional[str] = None
    notes: Optional[str] = None
    total_amount: Decimal
    items: List[QuotationItemResponse] = Field(default_factory=list)
    created_at: datetime
    updated_at: datetime
