from datetime import datetime
from decimal import Decimal
from typing import Any, Optional
from pydantic import BaseModel, ConfigDict, Field, field_validator


WHOLE_NUMBER_QTY_ERROR = "Quantity must be a whole number greater than zero."


def _validate_whole_number_quantity(value: Any) -> int:
    if isinstance(value, bool) or value is None:
        raise ValueError(WHOLE_NUMBER_QTY_ERROR)
    if isinstance(value, float):
        raise ValueError(WHOLE_NUMBER_QTY_ERROR)
    if isinstance(value, int):
        if value < 1:
            raise ValueError(WHOLE_NUMBER_QTY_ERROR)
        return value
    if isinstance(value, str):
        stripped = value.strip()
        if not stripped.isdigit():
            raise ValueError(WHOLE_NUMBER_QTY_ERROR)
        parsed = int(stripped)
        if parsed < 1:
            raise ValueError(WHOLE_NUMBER_QTY_ERROR)
        return parsed
    raise ValueError(WHOLE_NUMBER_QTY_ERROR)


class OpportunityItemCreate(BaseModel):
    service_id: str = Field(min_length=1, max_length=36)
    quantity: int
    description: Optional[str] = Field(default=None, max_length=2000)

    @field_validator("quantity", mode="before")
    @classmethod
    def validate_quantity_integer(cls, v: Any) -> int:
        return _validate_whole_number_quantity(v)


class OpportunityItemUpdate(BaseModel):
    quantity: Optional[int] = None
    description: Optional[str] = Field(default=None, max_length=2000)

    @field_validator("quantity", mode="before")
    @classmethod
    def validate_quantity_integer(cls, v: Any) -> Optional[int]:
        if v is None:
            return None
        return _validate_whole_number_quantity(v)


class OpportunityItemRecordResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    opportunity_id: str
    service_id: str
    service_name: str
    service_code: str
    billing_unit: Optional[str] = None
    quantity: int
    unit_price: Decimal = Decimal("0.00")
    total_price: Decimal = Decimal("0.00")
    currency: str = "INR"
    currency_symbol: Optional[str] = None
    description: Optional[str] = None
    created_at: datetime
    updated_at: datetime
    created_by_id: Optional[str] = None
    updated_by_id: Optional[str] = None
