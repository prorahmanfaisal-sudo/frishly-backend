from datetime import date
from uuid import UUID

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.database import get_db
from app.models.user import User
from app.schemas.food_usage import (FoodUsageRequest, FoodUsageResult,
    FoodUsageResponse, WasteListResponse, WasteSummaryResponse)
from app.services import food_usage_service as service

router = APIRouter(prefix='/api', tags=['Food Usage & Waste'])


@router.post('/foods/{food_id}/usage', response_model=FoodUsageResult)
def record_usage(food_id: UUID, payload: FoodUsageRequest,
                 db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    return service.record_food_usage(db, current_user.id, food_id, payload)


@router.get('/waste', response_model=WasteListResponse)
def list_waste(start_date: date | None = None, end_date: date | None = None,
               limit: int = Query(50, ge=1, le=100), offset: int = Query(0, ge=0),
               db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    total, records = service.list_waste(db, current_user.id, start_date, end_date, limit, offset)
    return WasteListResponse(total=total, items=[FoodUsageResponse.model_validate(r) for r in records])


# Static route must precede the UUID route.
@router.get('/waste/summary', response_model=WasteSummaryResponse)
def summary(start_date: date | None = None, end_date: date | None = None,
            db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    return service.waste_summary(db, current_user.id, start_date, end_date)


@router.get('/waste/{waste_id}', response_model=FoodUsageResponse)
def detail(waste_id: UUID, db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    return service.get_waste(db, current_user.id, waste_id)
