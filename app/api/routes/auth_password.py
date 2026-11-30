
import hashlib
import logging
import secrets

from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.security import hash_password
from app.database import get_db

from app.models.user import User
from app.models.refresh_token import RefreshToken
from app.models.password_reset_token import PasswordResetToken

from app.schemas.auth import (
    ForgotPasswordRequest,
    ResetPasswordRequest,
)

from app.services.email_service import send_password_reset_link


router = APIRouter(
    prefix="/api/auth",
    tags=["Authentication"],
)

logger = logging.getLogger(__name__)


def hash_reset_token(token: str) -> str:
    return hashlib.sha256(
        token.encode("utf-8")
    ).hexdigest()


# =====================================
# FORGOT PASSWORD
# =====================================

@router.post("/forgot-password")
def forgot_password(
    data: ForgotPasswordRequest,
    db: Session = Depends(get_db),
):
    email = str(data.email).strip().lower()

    generic_message = {
        "message": (
            "If an account exists for this email, "
            "password reset instructions will be sent."
        )
    }

    user = db.scalar(
        select(User).where(User.email == email)
    )

    if user is None or not user.is_active:
        return generic_message

    now = datetime.now(timezone.utc)

    # Invalidate previous unused reset tokens
    db.execute(
        update(PasswordResetToken)
        .where(
            PasswordResetToken.user_id == user.id,
            PasswordResetToken.used_at.is_(None),
        )
        .values(used_at=now)
    )

    raw_token = secrets.token_urlsafe(32)

    token_record = PasswordResetToken(
        user_id=user.id,
        token_hash=hash_reset_token(raw_token),
        expires_at=now + timedelta(
            minutes=settings.RESET_TOKEN_EXPIRE_MINUTES
        ),
    )

    db.add(token_record)
    db.commit()

    try:
        send_password_reset_link(
            recipient=user.email,
            token=raw_token,
        )
    except Exception:
        logger.exception(
            "Failed to deliver password reset instructions"
        )

    return generic_message


# =====================================
# RESET PASSWORD
# =====================================

@router.post("/reset-password")
def reset_password(
    data: ResetPasswordRequest,
    db: Session = Depends(get_db),
):
    now = datetime.now(timezone.utc)

    token_hash = hash_reset_token(data.token)

    # Claim the token atomically.
    # Expired or previously used tokens are rejected.
    statement = (
        update(PasswordResetToken)
        .where(
            PasswordResetToken.token_hash == token_hash,
            PasswordResetToken.used_at.is_(None),
            PasswordResetToken.expires_at > now,
        )
        .values(used_at=now)
        .returning(PasswordResetToken.user_id)
    )

    user_id = db.execute(
        statement
    ).scalar_one_or_none()

    if user_id is None:
        db.rollback()
        raise HTTPException(
            status_code=400,
            detail="Invalid or expired reset token",
        )

    user = db.get(User, user_id)

    if user is None or not user.is_active:
        db.rollback()
        raise HTTPException(
            status_code=400,
            detail="Invalid or expired reset token",
        )

    # Hash the new password
    user.password_hash = hash_password(
        data.new_password
    )

    # Invalidate all other unused reset tokens
    db.execute(
        update(PasswordResetToken)
        .where(
            PasswordResetToken.user_id == user.id,
            PasswordResetToken.used_at.is_(None),
        )
        .values(used_at=now)
    )

    # Revoke all existing refresh-token sessions
    db.execute(
        update(RefreshToken)
        .where(
            RefreshToken.user_id == user.id,
            RefreshToken.revoked_at.is_(None),
        )
        .values(revoked_at=now)
    )

    db.commit()

    return {
        "message": (
            "Password reset successfully. "
            "Please log in with your new password."
        )
    }
