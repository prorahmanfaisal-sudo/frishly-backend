from uuid import UUID

from fastapi import (
    APIRouter,
    Depends,
    Query,
    Response,
    status,
)

from sqlalchemy.orm import Session

from app.database import get_db
from app.api.deps import get_current_user
from app.models.user import User

from app.schemas.food_inventory import (
    FoodCreate,
    FoodUpdate,
    FoodResponse,
    FoodListResponse,
    FoodStatus,
    ExpiryStatus,
)

from app.services import food_service


router = APIRouter(
    prefix="/api/foods",
    tags=["Food Inventory"],
)


@router.post(
    "",
    response_model=FoodResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_food(
    payload: FoodCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):

    food = food_service.create_food(
        db=db,
        user_id=current_user.id,
        payload=payload,
    )

    return food_service.serialize_food(food)


@router.get(
    "",
    response_model=FoodListResponse,
)
def list_foods(
    food_status: FoodStatus | None = Query(
        default="active",
        alias="status",
    ),
    category: str | None = Query(
        default=None,
        max_length=50,
    ),
    search: str | None = Query(
        default=None,
        max_length=150,
    ),
    expiry_status: ExpiryStatus | None = None,
    limit: int = Query(
        default=50,
        ge=1,
        le=100,
    ),
    offset: int = Query(
        default=0,
        ge=0,
    ),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):

    total, foods = food_service.get_foods(
        db=db,
        user_id=current_user.id,
        food_status=food_status,
        category=category,
        search=search,
        expiry_status=expiry_status,
        limit=limit,
        offset=offset,
    )

    return FoodListResponse(
        total=total,
        items=[
            food_service.serialize_food(food)
            for food in foods
        ],
    )


@router.get(
    "/expiring-soon",
    response_model=FoodListResponse,
)
def list_expiring_foods(
    limit: int = Query(
        default=50,
        ge=1,
        le=100,
    ),
    offset: int = Query(
        default=0,
        ge=0,
    ),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):

    total, foods = food_service.get_expiring_foods(
        db=db,
        user_id=current_user.id,
        limit=limit,
        offset=offset,
    )

    return FoodListResponse(
        total=total,
        items=[
            food_service.serialize_food(food)
            for food in foods
        ],
    )


@router.get(
    "/{food_id}",
    response_model=FoodResponse,
)
def get_food(
    food_id: UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):

    food = food_service.get_food_by_id(
        db=db,
        user_id=current_user.id,
        food_id=food_id,
    )

    return food_service.serialize_food(food)


@router.patch(
    "/{food_id}",
    response_model=FoodResponse,
)
def update_food(
    food_id: UUID,
    payload: FoodUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):

    food = food_service.update_food(
        db=db,
        user_id=current_user.id,
        food_id=food_id,
        payload=payload,
    )

    return food_service.serialize_food(food)


@router.delete(
    "/{food_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
def delete_food(
    food_id: UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):

    food_service.delete_food(
        db=db,
        user_id=current_user.id,
        food_id=food_id,
    )

    return Response(
        status_code=status.HTTP_204_NO_CONTENT
    )