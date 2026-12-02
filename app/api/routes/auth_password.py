
import hashlib
import hmac
import logging
import secrets

from datetime import datetime, timedelta, timezone
from uuid import uuid4

from fastapi import (
    APIRouter,
    BackgroundTasks,
    Depends,
    HTTPException,
)
from sqlalchemy import func, select, update
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.security import hash_password
from app.database import get_db

from app.models.user import User
from app.models.refresh_token import RefreshToken
from app.models.password_reset_token import PasswordResetToken

from app.schemas.auth import (
    ForgotPasswordRequest,
    VerifyOTPRequest,
    VerifyOTPResponse,
    ResetPasswordRequest,
)

from app.services.email_service import (
    send_password_reset_otp,
)


router = APIRouter(
    prefix="/api/auth",
    tags=["Authentication"],
)

logger = logging.getLogger(__name__)


def hash_reset_token(token: str) -> str:
    return hashlib.sha256(
        token.encode("utf-8")
    ).hexdigest()


def hash_otp(user_id, challenge_id, otp: str) -> str:
    message = (
        f"password-reset:{user_id}:{challenge_id}:{otp}"
    )

    return hmac.new(
        settings.OTP_HMAC_SECRET.encode("utf-8"),
        message.encode("utf-8"),
        hashlib.sha256,
    ).hexdigest()


def deliver_otp(recipient: str, otp: str) -> None:
    try:
        send_password_reset_otp(
            recipient=recipient,
            otp=otp,
        )

    except RuntimeError as exc:
        logger.error(
            "OTP delivery failed: %s",
            str(exc),
        )

    except Exception as exc:
        logger.error(
            "OTP delivery failed: %s",
            type(exc).__name__,
        )


# =====================================
# FORGOT PASSWORD / SEND OTP
# =====================================

@router.post("/forgot-password")
def forgot_password(
    data: ForgotPasswordRequest,
    background_tasks: BackgroundTasks,
    db: Session = Depends(get_db),
):
    email = str(data.email).strip().lower()

    generic_message = {
        "message": (
            "If an account exists for this email, "
            "a verification code will be sent."
        )
    }

    # Lock the user row to prevent concurrent
    # requests bypassing OTP rate limits.
    user = db.scalar(
        select(User)
        .where(User.email == email)
        .with_for_update()
    )

    if user is None or not user.is_active:
        db.rollback()
        return generic_message

    now = datetime.now(timezone.utc)

    # Rate limit: maximum requests per hour
    request_count, last_request_at = db.execute(
        select(
            func.count(PasswordResetToken.id),
            func.max(PasswordResetToken.created_at),
        ).where(
            PasswordResetToken.user_id == user.id,
            PasswordResetToken.purpose == "otp",
            PasswordResetToken.created_at
            > now - timedelta(hours=1),
        )
    ).one()

    if request_count >= settings.OTP_MAX_REQUESTS_PER_HOUR:
        db.rollback()
        return generic_message

    # Resend cooldown
    if last_request_at is not None:
        elapsed = (
            now - last_request_at
        ).total_seconds()

        if elapsed < settings.OTP_RESEND_SECONDS:
            db.rollback()
            return generic_message

    # Invalidate previous unused challenges
    # and previously issued reset tokens.
    db.execute(
        update(PasswordResetToken)
        .where(
            PasswordResetToken.user_id == user.id,
            PasswordResetToken.used_at.is_(None),
        )
        .values(used_at=now)
    )

    # Generate a secure six-digit OTP
    otp = f"{secrets.randbelow(1_000_000):06d}"

    challenge_id = uuid4()

    token_record = PasswordResetToken(
        id=challenge_id,
        user_id=user.id,
        token_hash=hash_otp(
            user.id,
            challenge_id,
            otp,
        ),
        purpose="otp",
        attempt_count=0,
        created_at=now,
        expires_at=now + timedelta(
            minutes=settings.OTP_EXPIRE_MINUTES
        ),
    )

    recipient = user.email

    db.add(token_record)
    db.commit()

    # Deliver after the response, so email delivery
    # does not reveal whether the account exists
    # through a long SMTP/API request.
    background_tasks.add_task(
        deliver_otp,
        recipient,
        otp,
    )

    return generic_message


# =====================================
# VERIFY OTP
# =====================================

@router.post(
    "/verify-otp",
    response_model=VerifyOTPResponse,
)
def verify_otp(
    data: VerifyOTPRequest,
    db: Session = Depends(get_db),
):
    email = str(data.email).strip().lower()

    invalid_message = (
        "Invalid or expired verification code"
    )

    user = db.scalar(
        select(User)
        .where(User.email == email)
        .with_for_update()
    )

    if user is None or not user.is_active:
        db.rollback()

        raise HTTPException(
            status_code=400,
            detail=invalid_message,
        )

    now = datetime.now(timezone.utc)

    otp_record = db.scalar(
        select(PasswordResetToken)
        .where(
            PasswordResetToken.user_id == user.id,
            PasswordResetToken.purpose == "otp",
            PasswordResetToken.used_at.is_(None),
            PasswordResetToken.expires_at > now,
        )
        .order_by(
            PasswordResetToken.created_at.desc()
        )
        .limit(1)
    )

    if otp_record is None:
        db.rollback()

        raise HTTPException(
            status_code=400,
            detail=invalid_message,
        )

    if otp_record.attempt_count >= settings.OTP_MAX_ATTEMPTS:
        otp_record.used_at = now
        db.commit()

        raise HTTPException(
            status_code=400,
            detail=invalid_message,
        )

    submitted_hash = hash_otp(
        user.id,
        otp_record.id,
        data.otp,
    )

    # Count every unsuccessful verification
    if not hmac.compare_digest(
        otp_record.token_hash,
        submitted_hash,
    ):
        otp_record.attempt_count += 1

        if (
            otp_record.attempt_count
            >= settings.OTP_MAX_ATTEMPTS
        ):
            otp_record.used_at = now

        db.commit()

        raise HTTPException(
            status_code=400,
            detail=invalid_message,
        )

    # OTP is correct: invalidate unused tokens
    db.execute(
        update(PasswordResetToken)
        .where(
            PasswordResetToken.user_id == user.id,
            PasswordResetToken.used_at.is_(None),
        )
        .values(used_at=now)
    )

    # Generate a separate secure reset token
    raw_reset_token = secrets.token_urlsafe(32)

    reset_record = PasswordResetToken(
        user_id=user.id,
        token_hash=hash_reset_token(
            raw_reset_token
        ),
        purpose="verified_reset",
        attempt_count=0,
        created_at=now,
        expires_at=now + timedelta(
            minutes=settings.RESET_TOKEN_EXPIRE_MINUTES
        ),
    )

    db.add(reset_record)
    db.commit()

    return {
        "message": "OTP verified successfully",
        "reset_token": raw_reset_token,
        "expires_in": (
            settings.RESET_TOKEN_EXPIRE_MINUTES * 60
        ),
    }


# =====================================
# RESET PASSWORD
# =====================================

@router.post("/reset-password")
def reset_password(
    data: ResetPasswordRequest,
    db: Session = Depends(get_db),
):
    invalid_message = "Invalid or expired reset token"

    token_hash = hash_reset_token(data.token)

    # Find the token owner
    user_id = db.scalar(
        select(PasswordResetToken.user_id)
        .where(
            PasswordResetToken.token_hash == token_hash,
            PasswordResetToken.purpose == "verified_reset",
        )
    )

    if user_id is None:
        db.rollback()

        raise HTTPException(
            status_code=400,
            detail=invalid_message,
        )

    # Lock the user before changing password
    user = db.scalar(
        select(User)
        .where(User.id == user_id)
        .with_for_update()
    )

    if user is None or not user.is_active:
        db.rollback()

        raise HTTPException(
            status_code=400,
            detail=invalid_message,
        )

    now = datetime.now(timezone.utc)

    # Claim the reset token atomically
    statement = (
        update(PasswordResetToken)
        .where(
            PasswordResetToken.token_hash == token_hash,
            PasswordResetToken.purpose == "verified_reset",
            PasswordResetToken.used_at.is_(None),
            PasswordResetToken.expires_at > now,
        )
        .values(used_at=now)
        .returning(PasswordResetToken.user_id)
    )

    claimed_user_id = db.execute(
        statement
    ).scalar_one_or_none()

    if claimed_user_id is None:
        db.rollback()

        raise HTTPException(
            status_code=400,
            detail=invalid_message,
        )

    # Update user password
    user.password_hash = hash_password(
        data.new_password
    )

    # Invalidate all other reset tokens and OTPs
    db.execute(
        update(PasswordResetToken)
        .where(
            PasswordResetToken.user_id == user.id,
            PasswordResetToken.used_at.is_(None),
        )
        .values(used_at=now)
    )

    # Revoke all refresh-token sessions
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
