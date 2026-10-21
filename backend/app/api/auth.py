import secrets
from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.core.config import get_settings
from app.core.security import create_access_token, hash_password, verify_password
from app.db.session import get_db
from app.models.user import User
from app.schemas.auth import (
    ForgotPasswordRequest,
    LoginRequest,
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
    return datetime.now(timezone.utc)


def _token() -> str:
    return secrets.token_urlsafe(32)


def _verify_url(token: str) -> str:
    settings = get_settings()
    return f"{settings.web_public_url.rstrip('/')}/verify-email?token={token}"


def _reset_url(token: str) -> str:
    settings = get_settings()
    return f"{settings.web_public_url.rstrip('/')}/reset-password?token={token}"


def _dev_expose_links() -> bool:
    settings = get_settings()
    return settings.app_env == "development" or not settings.smtp_host


@router.post("/register", response_model=RegisterResponse, status_code=status.HTTP_201_CREATED)
def register(body: RegisterRequest, db: Session = Depends(get_db)) -> RegisterResponse:
    settings = get_settings()
    existing = db.scalars(select(User).where(User.email == body.email.lower())).first()
    if existing:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Email already registered")

    if settings.demo_mode:
        user = User(
            email=body.email.lower(),
            password_hash=hash_password(body.password),
            first_name=body.first_name.strip(),
            last_name=body.last_name.strip(),
            phone=body.phone.strip(),
            email_verified=True,
            email_verify_token=None,
            email_verify_expires=None,
        )
        db.add(user)
        db.commit()
        return RegisterResponse(
            message="Konto utworzone (tryb demo — bez potwierdzenia e-mail). Możesz się zalogować.",
            email=user.email,
            verify_url=None,
        )

    token = _token()
    user = User(
        email=body.email.lower(),
        password_hash=hash_password(body.password),
        first_name=body.first_name.strip(),
        last_name=body.last_name.strip(),
        phone=body.phone.strip(),
        email_verified=False,
        email_verify_token=token,
        email_verify_expires=_utcnow() + timedelta(hours=24),
    )
    db.add(user)
    db.commit()

    url = _verify_url(token)
    send_verification_email(to=user.email, first_name=user.first_name, verify_url=url)

    return RegisterResponse(
        message="Konto utworzone. Sprawdź e-mail i potwierdź adres, zanim się zalogujesz.",
        email=user.email,
        verify_url=url if _dev_expose_links() else None,
    )


@router.post("/login", response_model=TokenResponse)
def login(body: LoginRequest, db: Session = Depends(get_db)) -> TokenResponse:
    user = db.scalars(select(User).where(User.email == body.email.lower())).first()
    if not user or not verify_password(body.password, user.password_hash):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid credentials")
    if not user.email_verified:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Email not verified. Check your inbox or request a new confirmation link.",
        )
    token = create_access_token(str(user.id), {"email": user.email})
    return TokenResponse(access_token=token)


@router.get("/verify-email", response_model=MessageResponse)
def verify_email(token: str, db: Session = Depends(get_db)) -> MessageResponse:
    user = db.scalars(select(User).where(User.email_verify_token == token)).first()
    if not user:
        raise HTTPException(status_code=400, detail="Invalid or expired verification link")
    if user.email_verify_expires and user.email_verify_expires < _utcnow():
        raise HTTPException(status_code=400, detail="Verification link expired")
    user.email_verified = True
    user.email_verify_token = None
    user.email_verify_expires = None
    db.commit()
    return MessageResponse(message="E-mail potwierdzony. Możesz się zalogować.")


@router.post("/resend-verification", response_model=MessageResponse)
def resend_verification(body: ResendVerificationRequest, db: Session = Depends(get_db)) -> MessageResponse:
    user = db.scalars(select(User).where(User.email == body.email.lower())).first()
    # Always same message (no email enumeration)
    generic = MessageResponse(message="Jeśli konto istnieje i nie jest potwierdzone, wysłaliśmy nowy link.")
    if not user or user.email_verified:
        return generic
    token = _token()
    user.email_verify_token = token
    user.email_verify_expires = _utcnow() + timedelta(hours=24)
    db.commit()
    url = _verify_url(token)
    send_verification_email(to=user.email, first_name=user.first_name, verify_url=url)
    if _dev_expose_links():
        return MessageResponse(message=generic.message, action_url=url)
    return generic


@router.post("/forgot-password", response_model=MessageResponse)
def forgot_password(body: ForgotPasswordRequest, db: Session = Depends(get_db)) -> MessageResponse:
    generic = MessageResponse(message="Jeśli konto istnieje, wysłaliśmy link do resetu hasła.")
    user = db.scalars(select(User).where(User.email == body.email.lower())).first()
    if not user:
        return generic
    token = _token()
    user.password_reset_token = token
    user.password_reset_expires = _utcnow() + timedelta(hours=1)
    db.commit()
    url = _reset_url(token)
    send_password_reset_email(to=user.email, first_name=user.first_name, reset_url=url)
    if _dev_expose_links():
        return MessageResponse(message=generic.message, action_url=url)
    return generic


@router.post("/reset-password", response_model=MessageResponse)
def reset_password(body: ResetPasswordRequest, db: Session = Depends(get_db)) -> MessageResponse:
    user = db.scalars(select(User).where(User.password_reset_token == body.token)).first()
    if not user:
        raise HTTPException(status_code=400, detail="Invalid or expired reset link")
    if user.password_reset_expires and user.password_reset_expires < _utcnow():
        raise HTTPException(status_code=400, detail="Reset link expired")
    user.password_hash = hash_password(body.password)
    user.password_reset_token = None
    user.password_reset_expires = None
    # Confirming email via successful account recovery is reasonable
    if not user.email_verified:
        user.email_verified = True
        user.email_verify_token = None
        user.email_verify_expires = None
    db.commit()
    return MessageResponse(message="Hasło zmienione. Możesz się zalogować.")


@router.get("/me", response_model=UserOut)
def me(user: User = Depends(get_current_user)) -> User:
    return user
