from datetime import date, datetime, time, timedelta
from decimal import Decimal
from uuid import UUID

from fastapi import HTTPException
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models.food_inventory import FoodInventory
from app.models.food_usage_record import FoodUsageRecord
from app.models.user import User
from app.schemas.food_usage import FoodUsageRequest, FoodUsageResult, FoodUsageResponse, WasteSummaryResponse
from app.services.food_service import APP_TIMEZONE
from app.services.food_usage_calculation import calculate_food_usage


def record_food_usage(db: Session, user_id: UUID, food_id: UUID,
                      payload: FoodUsageRequest) -> FoodUsageResult:
    # Serialize usage operations for this user, including requests with the same
    # request_id against different items. PostgreSQL holds locks until commit.
    try:
        user = db.scalar(select(User).where(User.id == user_id)
                         .with_for_update().execution_options(populate_existing=True))
        if user is None or not user.is_active:
            raise HTTPException(401, 'Invalid or expired authentication token')

        previous = db.scalar(select(FoodUsageRecord).where(
            FoodUsageRecord.user_id == user_id,
            FoodUsageRecord.request_id == payload.request_id,
        ))
        if previous is not None:
            if (previous.food_id, previous.action, previous.quantity,
                    previous.reason, previous.notes) != (
                    food_id, payload.action, payload.quantity,
                    payload.reason, payload.notes):
                raise HTTPException(409, 'Request ID already used for a different transaction.')
            result = FoodUsageResult(record=FoodUsageResponse.model_validate(previous), replayed=True)
            db.commit()
            return result

        food = db.scalar(select(FoodInventory).where(
            FoodInventory.id == food_id, FoodInventory.user_id == user_id,
        ).with_for_update().execution_options(populate_existing=True))
        if food is None:
            raise HTTPException(404, 'Food item not found.')
        if food.status != 'active':
            raise HTTPException(409, 'Only active food items can be consumed or wasted.')
        if payload.quantity > food.quantity:
            raise HTTPException(409, 'Quantity exceeds available stock. Refresh inventory.')
        try:
            usage = calculate_food_usage(quantity=food.quantity, value=food.price,
                                         amount=payload.quantity, action=payload.action)
        except ValueError as exc:
            raise HTTPException(400, str(exc)) from exc

        record = FoodUsageRecord(
            user_id=user_id, request_id=payload.request_id, food_id=food.id,
            food_name=food.name, category=food.category, unit=food.unit,
            action=payload.action, quantity=usage.used_quantity,
            used_value=usage.used_value, estimated_loss=usage.estimated_loss,
            remaining_quantity=usage.remaining_quantity,
            remaining_value=usage.remaining_value, status_after=usage.next_status,
            reason=payload.reason, notes=payload.notes,
        )
        food.quantity = usage.remaining_quantity
        food.price = usage.remaining_value
        food.status = usage.next_status
        db.add(record)
        db.flush()
        db.refresh(record)
        result = FoodUsageResult(record=FoodUsageResponse.model_validate(record))
        db.commit()
        return result
    except Exception:
        db.rollback()
        raise


def waste_filters(user_id: UUID, start_date: date | None, end_date: date | None):
    if start_date is not None and end_date is not None and start_date > end_date:
        raise HTTPException(422, 'start_date must not be after end_date.')
    filters = [FoodUsageRecord.user_id == user_id, FoodUsageRecord.action == 'wasted']
    if start_date is not None:
        filters.append(FoodUsageRecord.created_at >= datetime.combine(start_date, time.min, tzinfo=APP_TIMEZONE))
    if end_date is not None and end_date < date.max:
        filters.append(FoodUsageRecord.created_at < datetime.combine(end_date + timedelta(days=1), time.min, tzinfo=APP_TIMEZONE))
    return filters


def list_waste(db: Session, user_id: UUID, start_date: date | None,
               end_date: date | None, limit: int, offset: int):
    filters = waste_filters(user_id, start_date, end_date)
    total = db.scalar(select(func.count()).select_from(FoodUsageRecord).where(*filters)) or 0
    records = db.scalars(select(FoodUsageRecord).where(*filters).order_by(
        FoodUsageRecord.created_at.desc(), FoodUsageRecord.id.desc(),
    ).offset(offset).limit(limit)).all()
    return total, records


def get_waste(db: Session, user_id: UUID, waste_id: UUID):
    record = db.scalar(select(FoodUsageRecord).where(
        FoodUsageRecord.id == waste_id, FoodUsageRecord.user_id == user_id,
        FoodUsageRecord.action == 'wasted',
    ))
    if record is None:
        raise HTTPException(404, 'Waste record not found.')
    return record


def waste_summary(db: Session, user_id: UUID, start_date: date | None,
                  end_date: date | None) -> WasteSummaryResponse:
    filters = waste_filters(user_id, start_date, end_date)
    count, loss = db.execute(select(func.count(FoodUsageRecord.id),
        func.coalesce(func.sum(FoodUsageRecord.estimated_loss), Decimal('0.00')),
    ).where(*filters)).one()
    return WasteSummaryResponse(total_records=count, total_estimated_loss=loss)
