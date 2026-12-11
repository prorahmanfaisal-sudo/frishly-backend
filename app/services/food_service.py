from datetime import date, datetime, timedelta, timezone
from uuid import UUID

from fastapi import HTTPException, status
from sqlalchemy import select, func
from sqlalchemy.orm import Session

from app.models.food_inventory import FoodInventory

from app.schemas.food_inventory import (
    FoodCreate,
    FoodUpdate,
    FoodResponse,
)


EXPIRING_SOON_DAYS = 3

# Malaysia timezone (UTC+8)
APP_TIMEZONE = timezone(timedelta(hours=8))


def get_today() -> date:
    return datetime.now(APP_TIMEZONE).date()


def calculate_days_remaining(
    expiry_date: date | None,
) -> int | None:

    if expiry_date is None:
        return None

    return (expiry_date - get_today()).days


def calculate_expiry_status(
    expiry_date: date | None,
) -> str:

    days_remaining = calculate_days_remaining(
        expiry_date
    )

    if days_remaining is None:
        return "unknown"

    if days_remaining < 0:
        return "expired"

    if days_remaining <= EXPIRING_SOON_DAYS:
        return "expiring_soon"

    return "fresh"


def serialize_food(
    food: FoodInventory,
) -> FoodResponse:

    return FoodResponse(
        id=food.id,
        user_id=food.user_id,
        name=food.name,
        category=food.category,
        quantity=food.quantity,
        unit=food.unit,
        price=food.price,
        purchase_date=food.purchase_date,
        expiry_date=food.expiry_date,
        storage_location=food.storage_location,
        image_url=food.image_url,
        notes=food.notes,
        status=food.status,
        days_remaining=calculate_days_remaining(
            food.expiry_date
        ),
        expiry_status=calculate_expiry_status(
            food.expiry_date
        ),
        created_at=food.created_at,
        updated_at=food.updated_at,
    )


def create_food(
    db: Session,
    user_id: UUID,
    payload: FoodCreate,
) -> FoodInventory:

    food = FoodInventory(
        user_id=user_id,
        **payload.model_dump(),
        status="active",
    )

    db.add(food)
    db.commit()
    db.refresh(food)

    return food


def get_food_by_id(
    db: Session,
    user_id: UUID,
    food_id: UUID,
    *,
    for_update: bool = False,
) -> FoodInventory:

    statement = select(FoodInventory).where(
        FoodInventory.id == food_id,
        FoodInventory.user_id == user_id,
    )

    if for_update:
        statement = statement.with_for_update().execution_options(populate_existing=True)

    food = db.scalar(statement)

    if food is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Food item not found.",
        )

    return food


def get_foods(
    db: Session,
    user_id: UUID,
    food_status: str | None = "active",
    category: str | None = None,
    search: str | None = None,
    expiry_status: str | None = None,
    limit: int = 50,
    offset: int = 0,
):

    statement = select(FoodInventory).where(
        FoodInventory.user_id == user_id,
    )

    if food_status:
        statement = statement.where(
            FoodInventory.status == food_status
        )

    if category:
        statement = statement.where(
            FoodInventory.category == category
        )

    if search:
        statement = statement.where(
            FoodInventory.name.icontains(
                search,
                autoescape=True,
            )
        )

    today = get_today()

    threshold = today + timedelta(
        days=EXPIRING_SOON_DAYS
    )

    if expiry_status == "fresh":
        statement = statement.where(
            FoodInventory.expiry_date > threshold
        )

    elif expiry_status == "expiring_soon":
        statement = statement.where(
            FoodInventory.expiry_date >= today,
            FoodInventory.expiry_date <= threshold,
        )

    elif expiry_status == "expired":
        statement = statement.where(
            FoodInventory.expiry_date < today
        )

    elif expiry_status == "unknown":
        statement = statement.where(
            FoodInventory.expiry_date.is_(None)
        )

    total = db.scalar(
        select(func.count()).select_from(
            statement.subquery()
        )
    ) or 0

    statement = (
        statement
        .order_by(
            FoodInventory.expiry_date.asc().nulls_last(),
            FoodInventory.created_at.desc(),
            FoodInventory.id.asc(),
        )
        .offset(offset)
        .limit(limit)
    )

    foods = db.scalars(statement).all()

    return total, foods


def get_expiring_foods(
    db: Session,
    user_id: UUID,
    limit: int = 50,
    offset: int = 0,
):

    return get_foods(
        db=db,
        user_id=user_id,
        food_status="active",
        expiry_status="expiring_soon",
        limit=limit,
        offset=offset,
    )


def update_food(
    db: Session,
    user_id: UUID,
    food_id: UUID,
    payload: FoodUpdate,
) -> FoodInventory:

    food = get_food_by_id(
        db=db,
        user_id=user_id,
        food_id=food_id,
        for_update=True,
    )

    if food.status != "active":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Only active food items can be edited.",
        )

    update_data = payload.model_dump(
        exclude_unset=True
    )

    purchase_date = update_data.get(
        "purchase_date",
        food.purchase_date,
    )

    expiry_date = update_data.get(
        "expiry_date",
        food.expiry_date,
    )

    if (
        purchase_date is not None
        and expiry_date is not None
        and expiry_date < purchase_date
    ):
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=(
                "Expiry date cannot be "
                "before purchase date."
            ),
        )

    for field, value in update_data.items():
        setattr(food, field, value)

    db.commit()
    db.refresh(food)

    return food


def delete_food(
    db: Session,
    user_id: UUID,
    food_id: UUID,
) -> None:

    food = get_food_by_id(
        db=db,
        user_id=user_id,
        food_id=food_id,
        for_update=True,
    )

    if food.status != "active":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Only active food items can be deleted.",
        )

    db.delete(food)
    db.commit()
