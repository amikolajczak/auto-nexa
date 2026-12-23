from collections.abc import Iterator
from urllib.parse import parse_qs, urlparse

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.security import hash_one_time_token
from tests.factories import make_user


class Outbox:
    """Captures links that would be emailed, so tests read them the way a user would."""

    def __init__(self) -> None:
        self.links: list[str] = []

    def capture(self, *, to: str, first_name: str, language: str, **links: str) -> None:
        self.links.extend(links.values())

    def last_token(self) -> str:
        return parse_qs(urlparse(self.links[-1]).query)["token"][0]


@pytest.fixture
def outbox(monkeypatch: pytest.MonkeyPatch) -> Outbox:
    box = Outbox()
    monkeypatch.setattr("app.api.auth.send_password_reset_email", box.capture)
    monkeypatch.setattr("app.api.auth.send_verification_email", box.capture)
    return box


@pytest.fixture
def verification_required(monkeypatch: pytest.MonkeyPatch) -> Iterator[None]:
    monkeypatch.setattr(get_settings(), "demo_mode", False)
    yield


def _login(client: TestClient, email: str, password: str) -> int:
    return client.post("/api/auth/login", json={"email": email, "password": password}).status_code


def test_forgot_password_never_returns_the_reset_link(client: TestClient, db_session: Session, outbox: Outbox) -> None:
    user = make_user(db_session)

    res = client.post("/api/auth/forgot-password", json={"email": user.email})

    assert res.status_code == 200
    assert set(res.json()) == {"message", "code"}
    assert outbox.last_token() not in res.text


def test_forgot_password_response_does_not_reveal_whether_account_exists(
    client: TestClient, db_session: Session, outbox: Outbox
) -> None:
    user = make_user(db_session)

    known = client.post("/api/auth/forgot-password", json={"email": user.email})
    unknown = client.post("/api/auth/forgot-password", json={"email": "nobody@example.com"})

    assert known.json() == unknown.json()


def test_password_reset_with_emailed_token_is_single_use(
    client: TestClient, db_session: Session, outbox: Outbox
) -> None:
    user = make_user(db_session)
    client.post("/api/auth/forgot-password", json={"email": user.email})
    token = outbox.last_token()
    new_password = {"token": token, "password": "new-password-1", "password_confirm": "new-password-1"}

    first = client.post("/api/auth/reset-password", json=new_password)
    second = client.post("/api/auth/reset-password", json=new_password)

    assert first.status_code == 200
    assert second.status_code == 400
    assert _login(client, user.email, "new-password-1") == 200
    assert _login(client, user.email, "password123") == 401


def test_one_time_tokens_are_stored_only_as_hashes(client: TestClient, db_session: Session, outbox: Outbox) -> None:
    user = make_user(db_session)

    client.post("/api/auth/forgot-password", json={"email": user.email})
    db_session.refresh(user)

    token = outbox.last_token()
    assert user.password_reset_token_hash == hash_one_time_token(token)
    assert token not in user.password_reset_token_hash


def test_registration_requires_verification_outside_demo_mode(
    client: TestClient, outbox: Outbox, verification_required: None
) -> None:
    body = {
        "first_name": "Ewa",
        "last_name": "Nowak",
        "email": "ewa@example.com",
        "phone": "+48500600700",
        "password": "password123",
        "password_confirm": "password123",
    }

    registered = client.post("/api/auth/register", json=body)

    assert registered.status_code == 201
    assert set(registered.json()) == {"message", "code", "email"}
    assert registered.json()["code"] == "registered_verify_email"
    assert _login(client, "ewa@example.com", "password123") == 403

    verified = client.get("/api/auth/verify-email", params={"token": outbox.last_token()})

    assert verified.status_code == 200
    assert _login(client, "ewa@example.com", "password123") == 200
