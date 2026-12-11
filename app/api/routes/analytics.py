from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session
from app.api.deps import get_current_user
from app.database import get_db
from app.models.user import User
from app.schemas.analytics import AnalyticsResponse, Period
from app.services.analytics_service import analytics_summary

router = APIRouter(prefix='/api/analytics', tags=['Analytics'])

@router.get('/summary', response_model=AnalyticsResponse)
def summary(period: Period = 'month', db: Session = Depends(get_db),
            current_user: User = Depends(get_current_user)):
    return analytics_summary(db, current_user.id, period)
