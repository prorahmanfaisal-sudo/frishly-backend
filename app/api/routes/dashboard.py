from fastapi import APIRouter, Depends

from sqlalchemy.orm import Session

from app.database import get_db
from app.api.deps import get_current_user
from app.models.user import User

from app.schemas.dashboard import DashboardResponse

from app.services.dashboard_service import (
    get_dashboard_summary,
)


router = APIRouter(
    prefix="/api/dashboard",
    tags=["Dashboard"],
)


@router.get(
    "/summary",
    response_model=DashboardResponse,
)
def dashboard_summary(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):

    return get_dashboard_summary(
        db=db,
        user=current_user,
    )