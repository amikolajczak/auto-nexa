"""Error and message codes (ADR 0012): every response the UI shows carries a stable code."""

import re
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.api.errors import ErrorCode
from app.schemas.auth import MessageCode
from app.schemas.rules import ValidationCode
from tests.factories import auth_headers, make_listing, make_user

I18N = Path(__file__).resolve().parents[2] / "frontend" / "src" / "i18n"


def test_an_api_error_has_its_code_next_to_the_english_detail(client: TestClient) -> None:
    res = client.get("/api/listings/999999")

    assert res.status_code == 404
    assert res.json() == {"detail": "Listing not found", "code": "listing_not_found"}


def test_ownership_and_auth_errors_are_coded(client: TestClient, db_session: Session) -> None:
    listing = make_listing(db_session, make_user(db_session))

    forbidden = client.patch(
        f"/api/listings/{listing.id}", json={"price": "1"}, headers=auth_headers(make_user(db_session))
    )
    unauthenticated = client.get("/api/listings/mine")
    wrong_password = client.post("/api/auth/login", json={"email": "nobody@example.com", "password": "x"})

    assert (forbidden.status_code, forbidden.json()["code"]) == (403, "not_your_listing")
    assert (unauthenticated.status_code, unauthenticated.json()["code"]) == (401, "not_authenticated")
    assert (wrong_password.status_code, wrong_password.json()["code"]) == (401, "invalid_credentials")


REGISTRATION = {
    "first_name": "Ewa",
    "last_name": "Nowak",
    "email": "ewa@example.com",
    "phone": "+48 600 700 800",
    "password": "password123",
    "password_confirm": "password123",
}


@pytest.mark.parametrize(
    ("overrides", "issue"),
    [
        ({"phone": "+48 abc defg"}, ("phone_invalid", ["body", "phone"])),
        ({"password_confirm": "password124"}, ("passwords_mismatch", ["body", "password_confirm"])),
    ],
)
def test_own_validation_rules_are_coded_and_point_at_their_field(
    client: TestClient, overrides: dict[str, str], issue: tuple[str, list[str]]
) -> None:
    res = client.post("/api/auth/register", json=REGISTRATION | overrides)

    assert res.status_code == 422
    assert issue in [(item["type"], item["loc"]) for item in res.json()["detail"]]


def test_messages_for_the_user_are_coded(client: TestClient) -> None:
    res = client.post("/api/auth/forgot-password", json={"email": "nobody@example.com"})

    assert res.json()["code"] == "reset_link_sent"


def _keys(lang: str) -> set[str]:
    return set(re.findall(r'^\s*"([a-z]+\.[a-z0-9_]+)":', (I18N / f"{lang}.ts").read_text(encoding="utf-8"), re.M))


@pytest.mark.parametrize("lang", ["pl", "en"])
def test_every_code_has_a_translation_in_the_frontend(lang: str) -> None:
    # The UI shows the translation of a code; a code without one would fall back to English.
    expected = (
        {f"error.{code}" for code in ErrorCode}
        | {f"validation.{code}" for code in ValidationCode}
        | {f"message.{code}" for code in MessageCode}
    )

    assert expected - _keys(lang) == set()
