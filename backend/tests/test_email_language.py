"""Emails are sent in the language of the request that triggers them (ADR 0013)."""

from collections.abc import Iterator

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.core.config import get_settings
from tests.factories import make_user

Sent = list[dict[str, str]]


@pytest.fixture
def sent(monkeypatch: pytest.MonkeyPatch) -> Iterator[Sent]:
    """What would be delivered, rendered by the real templates."""
    box: Sent = []
    monkeypatch.setattr("app.services.email.send_email", lambda **email: box.append(email))
    monkeypatch.setattr(get_settings(), "demo_mode", False)
    yield box


def _register(client: TestClient, **extra: str) -> None:
    payload = {
        "first_name": "Ewa",
        "last_name": "Nowak",
        "email": "ewa@example.com",
        "phone": "+48 600 700 800",
        "password": "password123",
        "password_confirm": "password123",
    }
    assert client.post("/api/auth/register", json=payload | extra).status_code == 201


@pytest.mark.parametrize(
    ("language", "subject", "greeting"),
    [("en", "Confirm your Auto Nexa account", "Hi Ewa,"), ("pl", "Potwierdź konto Auto Nexa", "Cześć Ewa,")],
)
def test_the_verification_email_follows_the_ui_language(
    client: TestClient, sent: Sent, language: str, subject: str, greeting: str
) -> None:
    _register(client, language=language)

    assert [email["subject"] for email in sent] == [subject]
    assert sent[0]["body"].startswith(greeting)
    assert "/verify-email?token=" in sent[0]["body"]


def test_clients_that_send_no_language_get_polish(client: TestClient, sent: Sent) -> None:
    _register(client)

    assert sent[0]["subject"] == "Potwierdź konto Auto Nexa"


@pytest.mark.parametrize(
    ("language", "subjects"),
    [
        ("en", ["Reset your Auto Nexa password", "Confirm your Auto Nexa account"]),
        ("pl", ["Reset hasła Auto Nexa", "Potwierdź konto Auto Nexa"]),
    ],
)
def test_password_reset_and_resent_verification_follow_the_ui_language(
    client: TestClient, db_session: Session, sent: Sent, language: str, subjects: list[str]
) -> None:
    verified = make_user(db_session)
    unverified = make_user(db_session, email_verified=False)

    client.post("/api/auth/forgot-password", json={"email": verified.email, "language": language})
    client.post("/api/auth/resend-verification", json={"email": unverified.email, "language": language})

    assert [email["subject"] for email in sent] == subjects


def test_an_unsupported_language_is_rejected(client: TestClient) -> None:
    res = client.post("/api/auth/forgot-password", json={"email": "ewa@example.com", "language": "de"})

    assert res.status_code == 422
    assert res.json()["detail"][0]["loc"] == ["body", "language"]
