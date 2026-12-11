"""Request contract for recording consumption and waste from inventory."""
from datetime import datetime
from decimal import Decimal
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, model_validator

UsageAction = Literal['consumed', 'wasted']
WasteReason = Literal[
    'expired', 'spoiled', 'leftovers', 'overpurchased',
    'preparation_waste', 'other',
]


class FoodUsageRequest(BaseModel):
    model_config = ConfigDict(extra='forbid', str_strip_whitespace=True)

    request_id: UUID
    action: UsageAction
    quantity: Decimal = Field(gt=0, max_digits=10, decimal_places=3)
    reason: WasteReason | None = None
    notes: str | None = Field(default=None, max_length=2000)

    @model_validator(mode='after')
    def validate_reason(self):
        if self.action == 'wasted' and self.reason is None:
            raise ValueError('Waste reason is required.')
        if self.action == 'consumed' and self.reason is not None:
            raise ValueError('Waste reason is only allowed for wasted food.')
        return self


class FoodUsageResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    request_id: UUID
    food_id: UUID
    food_name: str
    category: str
    unit: str
    action: UsageAction
    quantity: Decimal
    used_value: Decimal
    estimated_loss: Decimal
    remaining_quantity: Decimal
    remaining_value: Decimal
    status_after: Literal['active', 'consumed', 'wasted']
    reason: WasteReason | None
    notes: str | None
    created_at: datetime


class FoodUsageResult(BaseModel):
    record: FoodUsageResponse
    replayed: bool = False


class WasteListResponse(BaseModel):
    total: int
    items: list[FoodUsageResponse]


class WasteSummaryResponse(BaseModel):
    total_records: int
    total_estimated_loss: Decimal
    currency: Literal['MYR'] = 'MYR'
