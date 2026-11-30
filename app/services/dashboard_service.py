from datetime import timedelta

from sqlalchemy import select, func, case
from sqlalchemy.orm import Session

from app.models.user import User
from app.models.food_inventory import FoodInventory

from app.schemas.dashboard import (
    DashboardUser,
    InventorySummary,
    DashboardResponse,
)

from app.services.food_service import (
    get_today,
    serialize_food,
    EXPIRING_SOON_DAYS,
)


def get_dashboard_summary(
    db: Session,
    user: User,
) -> DashboardResponse:

    today = get_today()

    threshold = today + timedelta(
        days=EXPIRING_SOON_DAYS
    )

    active = FoodInventory.status == "active"

    def count_when(condition):
        return func.count(
            case((condition, 1))
        )

    statement = (
        select(
            count_when(active).label(
                "total_active"
            ),

            count_when(
                active
                & (FoodInventory.expiry_date > threshold)
            ).label("fresh"),

            count_when(
                active
                & (FoodInventory.expiry_date >= today)
                & (FoodInventory.expiry_date <= threshold)
            ).label("expiring_soon"),

            count_when(
                active
                & (FoodInventory.expiry_date < today)
            ).label("expired"),

            count_when(
                active
                & FoodInventory.expiry_date.is_(None)
            ).label("unknown_expiry"),

            count_when(
                FoodInventory.status == "consumed"
            ).label("consumed"),

            count_when(
                FoodInventory.status == "wasted"
            ).label("wasted"),
        )
        .where(
            FoodInventory.user_id == user.id
        )
    )

    result = db.execute(
        statement
    ).mappings().one()

    expiring_statement = (
        select(FoodInventory)
        .where(
            FoodInventory.user_id == user.id,
            FoodInventory.status == "active",
            FoodInventory.expiry_date >= today,
            FoodInventory.expiry_date <= threshold,
        )
        .order_by(
            FoodInventory.expiry_date.asc(),
            FoodInventory.created_at.desc(),
            FoodInventory.id.asc(),
        )
        .limit(5)
    )

    expiring_foods = db.scalars(
        expiring_statement
    ).all()

    return DashboardResponse(
        user=DashboardUser(
            id=user.id,
            full_name=user.full_name,
            email=user.email,
        ),

        inventory=InventorySummary(
            **dict(result)
        ),

        expiring_items=[
            serialize_food(food)
            for food in expiring_foods
        ],

        waste_tracking_available=False,
    )