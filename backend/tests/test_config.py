from typing import Any

import pytest
from pydantic import ValidationError

from app.core.config import Settings

STRONG_SECRET = "x" * 48


def _settings(**overrides: Any) -> Settings:
    # _env_file=None: assertions must not depend on a developer's local .env
    return Settings(_env_file=None, **overrides)


def test_development_accepts_defaults() -> None:
    assert _settings(app_env="development").app_env == "development"


@pytest.mark.parametrize(
    "secret",
    ["dev-only-insecure-secret-change-me", "dev-secret-change-me", "change-me-to-a-long-random-string", "short"],
)
def test_production_rejects_placeholder_or_short_secret(secret: str) -> None:
    with pytest.raises(ValidationError, match="SECRET_KEY"):
        _settings(app_env="production", secret_key=secret)


def test_production_requires_smtp_when_email_verification_is_on() -> None:
    with pytest.raises(ValidationError, match="SMTP_HOST"):
        _settings(app_env="production", secret_key=STRONG_SECRET, demo_mode=False, smtp_host="")


def test_production_accepts_safe_configuration() -> None:
    settings = _settings(app_env="production", secret_key=STRONG_SECRET, demo_mode=False, smtp_host="smtp.example.com")

    assert settings.app_env == "production"


def test_unknown_environment_is_rejected() -> None:
    with pytest.raises(ValidationError):
        _settings(app_env="prod")
