from uuid import UUID

from pydantic import BaseModel

from app.schemas.food_inventory import FoodResponse


class DashboardUser(BaseModel):
    id: UUID
    full_name: str
    email: str


class InventorySummary(BaseModel):
    total_active: int = 0
    fresh: int = 0
    expiring_soon: int = 0
    expired: int = 0
    unknown_expiry: int = 0
    consumed: int = 0
    wasted: int = 0


class DashboardResponse(BaseModel):
    user: DashboardUser

    inventory: InventorySummary

    expiring_items: list[FoodResponse]

    waste_tracking_available: bool = False