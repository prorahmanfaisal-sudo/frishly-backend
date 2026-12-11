from datetime import date
from decimal import Decimal
from typing import Literal
from pydantic import BaseModel

Period = Literal['week', 'month', 'all']

class ActivityPoint(BaseModel):
    label: str
    consumed_records: int
    waste_records: int

class WasteBreakdown(BaseModel):
    label: str
    records: int
    estimated_loss: Decimal

class Recommendation(BaseModel):
    kind: Literal['food', 'category', 'reason']
    label: str
    records: int
    estimated_loss: Decimal
    title: str
    message: str

class AnalyticsResponse(BaseModel):
    period: Period
    start_date: date | None
    end_date: date
    timezone: str = 'Asia/Kuala_Lumpur'
    currency: str = 'MYR'
    consumed_records: int
    waste_records: int
    consumed_value: Decimal
    financial_loss: Decimal
    value_waste_rate: Decimal | None
    trend_granularity: Literal['day', 'month']
    trend: list[ActivityPoint]
    waste_by_category: list[WasteBreakdown]
    waste_by_reason: list[WasteBreakdown]
    recommendations: list[Recommendation]
