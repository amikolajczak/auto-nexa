from datetime import UTC, datetime, timedelta

from fastapi import APIRouter, Depends, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.api.errors import ApiError, ErrorCode
from app.core.config import get_settings
from app.core.security import (
    create_access_token,
    hash_one_time_token,
    hash_password,
    new_one_time_token,
    verify_password,
)
from app.db.session import get_db
from app.models.user import User
from app.schemas.auth import (
    ForgotPasswordRequest,
    LoginRequest,
    MessageCode,
    MessageResponse,
    RegisterRequest,
    RegisterResponse,
    ResendVerificationRequest,
    ResetPasswordRequest,
    TokenResponse,
    UserOut,
)
from app.services.email import send_password_reset_email, send_verification_email

router = APIRouter(prefix="/auth", tags=["auth"])


def _utcnow() -> datetime:
    return datetime.now(UTC)


def _verify_url(token: str) -> str:
    settings = get_settings()
    return f"{settings.web_public_url.rstrip('/')}/verify-email?token={token}"


def _reset_url(token: str) -> str:
    settings = get_settings()
    return f"{settings.web_public_url.rstrip('/')}/reset-password?token={token}"


@router.post("/register", response_model=RegisterResponse, status_code=status.HTTP_201_CREATED)
def register(body: RegisterRequest, db: Session = Depends(get_db)) -> RegisterResponse:
    settings = get_settings()
    existing = db.scalars(select(User).where(User.email == body.email.lower())).first()
    if existing:
        raise ApiError(status.HTTP_409_CONFLICT, ErrorCode.EMAIL_TAKEN, "Email already registered")

    if settings.demo_mode:
        user = User(
            email=body.email.lower(),
            password_hash=hash_password(body.password),
            first_name=body.first_name.strip(),
            last_name=body.last_name.strip(),
            phone=body.phone.strip(),
            email_verified=True,
        )
        db.add(user)
        db.commit()
        return RegisterResponse(
            message="Account created (demo mode, no email confirmation needed). You can log in now.",
            code=MessageCode.REGISTERED,
            email=user.email,
        )

    token, token_hash = new_one_time_token()
    user = User(
        email=body.email.lower(),
        password_hash=hash_password(body.password),
        first_name=body.first_name.strip(),
        last_name=body.last_name.strip(),
        phone=body.phone.strip(),
        email_verified=False,
        email_verify_token_hash=token_hash,
        email_verify_expires=_utcnow() + timedelta(hours=24),
    )
    db.add(user)
    db.commit()

    send_verification_email(
        to=user.email, first_name=user.first_name, verify_url=_verify_url(token), language=body.language
    )

    return RegisterResponse(
        message="Account created. Confirm your email address before logging in.",
        code=MessageCode.REGISTERED_VERIFY_EMAIL,
        email=user.email,
    )


@router.post("/login", response_model=TokenResponse)
def login(body: LoginRequest, db: Session = Depends(get_db)) -> TokenResponse:
    user = db.scalars(select(User).where(User.email == body.email.lower())).first()
    if not user or not verify_password(body.password, user.password_hash):
        raise ApiError(status.HTTP_401_UNAUTHORIZED, ErrorCode.INVALID_CREDENTIALS, "Invalid credentials")
    if not user.email_verified:
        raise ApiError(
            status.HTTP_403_FORBIDDEN,
            ErrorCode.EMAIL_NOT_VERIFIED,
            "Email not verified. Check your inbox or request a new confirmation link.",
        )
    token = create_access_token(str(user.id), {"email": user.email})
    return TokenResponse(access_token=token)


@router.get("/verify-email", response_model=MessageResponse)
def verify_email(token: str, db: Session = Depends(get_db)) -> MessageResponse:
    user = db.scalars(select(User).where(User.email_verify_token_hash == hash_one_time_token(token))).first()
    if not user:
        raise ApiError(400, ErrorCode.VERIFY_LINK_INVALID, "Invalid or expired verification link")
    if user.email_verify_expires and user.email_verify_expires < _utcnow():
        raise ApiError(400, ErrorCode.VERIFY_LINK_EXPIRED, "Verification link expired")
    user.email_verified = True
    user.email_verify_token_hash = None
    user.email_verify_expires = None
    db.commit()
    return MessageResponse(message="Email confirmed. You can log in now.", code=MessageCode.EMAIL_VERIFIED)


@router.post("/resend-verification", response_model=MessageResponse)
def resend_verification(body: ResendVerificationRequest, db: Session = Depends(get_db)) -> MessageResponse:
    user = db.scalars(select(User).where(User.email == body.email.lower())).first()
    # Always same message (no email enumeration)
    generic = MessageResponse(
        message="If the account exists and is not confirmed yet, we sent a new link.",
        code=MessageCode.VERIFICATION_SENT,
    )
    if not user or user.email_verified:
        return generic
    token, user.email_verify_token_hash = new_one_time_token()
    user.email_verify_expires = _utcnow() + timedelta(hours=24)
    db.commit()
    url = _verify_url(token)
    send_verification_email(to=user.email, first_name=user.first_name, verify_url=url, language=body.language)
    return generic


@router.post("/forgot-password", response_model=MessageResponse)
def forgot_password(body: ForgotPasswordRequest, db: Session = Depends(get_db)) -> MessageResponse:
    generic = MessageResponse(
        message="If the account exists, we sent a password reset link.", code=MessageCode.RESET_LINK_SENT
    )
    user = db.scalars(select(User).where(User.email == body.email.lower())).first()
    if not user:
        return generic
    token, user.password_reset_token_hash = new_one_time_token()
    user.password_reset_expires = _utcnow() + timedelta(hours=1)
    db.commit()
    url = _reset_url(token)
    send_password_reset_email(to=user.email, first_name=user.first_name, reset_url=url, language=body.language)
    return generic


@router.post("/reset-password", response_model=MessageResponse)
def reset_password(body: ResetPasswordRequest, db: Session = Depends(get_db)) -> MessageResponse:
    token_hash = hash_one_time_token(body.token)
    user = db.scalars(select(User).where(User.password_reset_token_hash == token_hash)).first()
    if not user:
        raise ApiError(400, ErrorCode.RESET_LINK_INVALID, "Invalid or expired reset link")
    if user.password_reset_expires and user.password_reset_expires < _utcnow():
        raise ApiError(400, ErrorCode.RESET_LINK_EXPIRED, "Reset link expired")
    user.password_hash = hash_password(body.password)
    user.password_reset_token_hash = None
    user.password_reset_expires = None
    # Confirming email via successful account recovery is reasonable
    if not user.email_verified:
        user.email_verified = True
        user.email_verify_token_hash = None
        user.email_verify_expires = None
    db.commit()
    return MessageResponse(message="Password changed. You can log in now.", code=MessageCode.PASSWORD_CHANGED)


@router.get("/me", response_model=UserOut)
def me(user: User = Depends(get_current_user)) -> User:
    return user
