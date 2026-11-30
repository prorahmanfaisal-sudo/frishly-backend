
import hashlib
import secrets
from datetime import datetime, timedelta, timezone
from uuid import UUID

from fastapi import (
    APIRouter,
    Depends,
    HTTPException,
    Response,
    status,
)
from sqlalchemy import select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.core.config import settings
from app.core.security import (
    create_access_token,
    hash_password,
    verify_password,
)
from app.database import get_db
from app.models.user import User
from app.models.refresh_token import RefreshToken
from app.schemas.auth import (
    RefreshTokenRequest,
    TokenResponse,
    UserLogin,
    UserRegister,
    UserResponse,
)


router = APIRouter(
    prefix="/api/auth",
    tags=["Authentication"],
)


# -------------------------------------
# REFRESH TOKEN HELPERS
# -------------------------------------

def hash_refresh_token(token: str) -> str:
    return hashlib.sha256(
        token.encode("utf-8")
    ).hexdigest()


def create_refresh_token(
    db: Session,
    user_id: UUID,
) -> str:
    raw_token = secrets.token_urlsafe(48)

    expires_at = datetime.now(
        timezone.utc
    ) + timedelta(
        days=settings.REFRESH_TOKEN_EXPIRE_DAYS
    )

    token_record = RefreshToken(
        user_id=user_id,
        token_hash=hash_refresh_token(raw_token),
        expires_at=expires_at,
    )

    db.add(token_record)

    return raw_token


def build_token_response(
    access_token: str,
    refresh_token: str,
) -> TokenResponse:
    return TokenResponse(
        access_token=access_token,
        refresh_token=refresh_token,
        token_type="bearer",
        expires_in=(
            settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60
        ),
    )


# -------------------------------------
# REGISTER
# -------------------------------------

@router.post(
    "/register",
    response_model=UserResponse,
    status_code=status.HTTP_201_CREATED,
)
def register(
    data: UserRegister,
    db: Session = Depends(get_db),
):
    existing_user = db.scalar(
        select(User).where(
            User.email == data.email
        )
    )

    if existing_user is not None:
        raise HTTPException(
            status_code=409,
            detail="Email is already registered",
        )

    new_user = User(
        full_name=data.full_name,
        email=data.email,
        password_hash=hash_password(data.password),
        is_active=True,
    )

    db.add(new_user)

    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=409,
            detail="Email is already registered",
        )

    db.refresh(new_user)

    return new_user


# -------------------------------------
# LOGIN
# -------------------------------------

@router.post(
    "/login",
    response_model=TokenResponse,
)
def login(
    data: UserLogin,
    db: Session = Depends(get_db),
):
    email = str(data.email).strip().lower()

    user = db.scalar(
        select(User).where(
            User.email == email
        )
    )

    if user is None or not verify_password(
        data.password,
        user.password_hash if user else "",
    ):
        raise HTTPException(
            status_code=401,
            detail="Invalid email or password",
        )

    if not user.is_active:
        raise HTTPException(
            status_code=403,
            detail="Account is inactive",
        )

    access_token = create_access_token(
        user.id
    )

    refresh_token = create_refresh_token(
        db,
        user.id,
    )

    db.commit()

    return build_token_response(
        access_token,
        refresh_token,
    )


# -------------------------------------
# REFRESH TOKEN
# -------------------------------------

@router.post(
    "/refresh",
    response_model=TokenResponse,
)
def refresh_access_token(
    data: RefreshTokenRequest,
    db: Session = Depends(get_db),
):
    now = datetime.now(timezone.utc)

    token_hash = hash_refresh_token(
        data.refresh_token
    )

    # Atomically revoke the old refresh token.
    # The same token cannot be refreshed twice.
    statement = (
        update(RefreshToken)
        .where(
            RefreshToken.token_hash == token_hash,
            RefreshToken.revoked_at.is_(None),
            RefreshToken.expires_at > now,
        )
        .values(revoked_at=now)
        .returning(RefreshToken.user_id)
    )

    user_id = db.execute(
        statement
    ).scalar_one_or_none()

    if user_id is None:
        raise HTTPException(
            status_code=401,
            detail="Invalid or expired refresh token",
        )

    user = db.get(User, user_id)

    if user is None or not user.is_active:
        db.commit()
        raise HTTPException(
            status_code=401,
            detail="Session is no longer valid",
        )

    new_access_token = create_access_token(
        user.id
    )

    new_refresh_token = create_refresh_token(
        db,
        user.id,
    )

    # Revoke old token and save new token together.
    db.commit()

    return build_token_response(
        new_access_token,
        new_refresh_token,
    )


# -------------------------------------
# LOGOUT
# -------------------------------------

@router.post(
    "/logout",
    status_code=status.HTTP_204_NO_CONTENT,
)
def logout(
    data: RefreshTokenRequest,
    db: Session = Depends(get_db),
):
    token_hash = hash_refresh_token(
        data.refresh_token
    )

    # Revoke this session's refresh token.
    statement = (
        update(RefreshToken)
        .where(
            RefreshToken.token_hash == token_hash,
            RefreshToken.revoked_at.is_(None),
        )
        .values(
            revoked_at=datetime.now(timezone.utc)
        )
    )

    db.execute(statement)
    db.commit()

    return Response(
        status_code=status.HTTP_204_NO_CONTENT
    )


# -------------------------------------
# CURRENT USER
# -------------------------------------

@router.get(
    "/me",
    response_model=UserResponse,
)
def get_my_profile(
    current_user: User = Depends(
        get_current_user
    ),
):
    return current_user
