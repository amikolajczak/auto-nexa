from typing import Any

import pytest
from sqlalchemy.orm import Session

from app.core.config import DEFAULT_DEMO_PASSWORD, Settings
from app.core.security import hash_password, verify_password
from app.models.user import User
from app.services.demo_account import DEMO_EMAIL, UnsafeDemoPassword, demo_password, ensure_demo_user

STRONG_SECRET = "x" * 48


def _settings(**overrides: Any) -> Settings:
    # _env_file=None: assertions must not depend on a developer's local .env
    return Settings(_env_file=None, **overrides)


def test_development_uses_the_published_default() -> None:
    assert demo_password(_settings()) == DEFAULT_DEMO_PASSWORD


def test_production_refuses_the_published_default() -> None:
    settings = _settings(app_env="production", secret_key=STRONG_SECRET)
    with pytest.raises(UnsafeDemoPassword, match="DEMO_PASSWORD"):
        demo_password(settings)


def test_production_accepts_its_own_password() -> None:
    settings = _settings(app_env="production", secret_key=STRONG_SECRET, demo_password="a-real-secret-42")
    assert demo_password(settings) == "a-real-secret-42"


def test_a_password_shorter_than_registration_allows_is_refused() -> None:
    with pytest.raises(UnsafeDemoPassword, match="at least 8"):
        demo_password(_settings(demo_password="short"))


def test_creates_the_demo_user_with_the_configured_password(db_session: Session) -> None:
    user, password_set = ensure_demo_user(db_session, _settings(demo_password="first-pass-1"))

    assert password_set
    assert user.email == DEMO_EMAIL and user.email_verified
    assert verify_password("first-pass-1", user.password_hash)


def test_changing_demo_password_updates_an_existing_user(db_session: Session) -> None:
    db_session.add(
        User(email=DEMO_EMAIL, password_hash=hash_password(DEFAULT_DEMO_PASSWORD), first_name="Demo", last_name="User")
    )
    db_session.flush()

    user, password_set = ensure_demo_user(db_session, _settings(demo_password="rotated-pass-2"))

    assert password_set
    assert verify_password("rotated-pass-2", user.password_hash)
    assert not verify_password(DEFAULT_DEMO_PASSWORD, user.password_hash)


def test_an_unchanged_password_is_left_alone(db_session: Session) -> None:
    ensure_demo_user(db_session, _settings())
    user, password_set = ensure_demo_user(db_session, _settings())

    assert not password_set
    assert verify_password(DEFAULT_DEMO_PASSWORD, user.password_hash)
