"""The seeded demo account: created once, its password kept in step with DEMO_PASSWORD."""

from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import DEFAULT_DEMO_PASSWORD, Settings
from app.core.security import hash_password, verify_password
from app.models.user import User

DEMO_EMAIL = "demo@example.com"
_MIN_PASSWORD_LENGTH = 8  # the same floor as registration (app.schemas.auth.NewPassword)


class UnsafeDemoPassword(ValueError):
    """The demo password would let anyone who read the README sign in, or is too short."""


def demo_password(settings: Settings) -> str:
    password = settings.demo_password
    if len(password) < _MIN_PASSWORD_LENGTH:
        raise UnsafeDemoPassword(f"DEMO_PASSWORD must be at least {_MIN_PASSWORD_LENGTH} characters")
    if settings.app_env == "production" and password == DEFAULT_DEMO_PASSWORD:
        raise UnsafeDemoPassword("DEMO_PASSWORD must be set in production: the default is published in the README")
    return password


def ensure_demo_user(db: Session, settings: Settings) -> tuple[User, bool]:
    """Create the demo user, or reset its password when DEMO_PASSWORD changed.

    Returns the user and whether its password was set or changed.
    """
    password = demo_password(settings)
    user = db.scalars(select(User).where(User.email == DEMO_EMAIL)).first()
    if user is None:
        user = User(
            email=DEMO_EMAIL,
            password_hash=hash_password(password),
            first_name="Demo",
            last_name="User",
            phone="+48123456789",
            email_verified=True,
        )
        db.add(user)
        db.flush()
        return user, True

    user.email_verified = True
    user.first_name = user.first_name or "Demo"
    user.last_name = user.last_name or "User"
    user.phone = user.phone or "+48123456789"
    changed = not verify_password(password, user.password_hash)
    if changed:
        user.password_hash = hash_password(password)
    db.flush()
    return user, changed
