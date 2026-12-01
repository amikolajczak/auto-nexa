from datetime import UTC, datetime, timedelta

import jwt
import pytest

from app.core.config import get_settings
from app.core.security import (
    ALGORITHM,
    create_access_token,
    decode_access_token,
    hash_password,
    verify_password,
)
from app.schemas.auth import ResetPasswordRequest

# Created with passlib's CryptContext(schemes=["bcrypt"]) before the migration to bcrypt.
LEGACY_PASSLIB_HASH = "$2b$12$3swoTclBMuefCn1RMIalLut8cg7CgWqK7d0p08Hh9EAnZrOrs5Bfi"


def test_password_round_trip() -> None:
    hashed = hash_password("correct horse")

    assert verify_password("correct horse", hashed)
    assert not verify_password("wrong horse", hashed)


def test_hashes_created_by_passlib_still_verify() -> None:
    assert verify_password("legacy-password-1", LEGACY_PASSLIB_HASH)
    assert not verify_password("legacy-password-2", LEGACY_PASSLIB_HASH)


def test_malformed_hash_does_not_raise() -> None:
    assert verify_password("anything", "not-a-bcrypt-hash") is False


def test_new_passwords_over_bcrypt_limit_are_rejected_at_the_boundary() -> None:
    too_long = "ż" * 40  # 40 characters, 80 bytes in UTF-8

    with pytest.raises(ValueError, match="72"):
        ResetPasswordRequest(token="t" * 16, password=too_long, password_confirm=too_long)


def test_access_token_round_trip() -> None:
    payload = decode_access_token(create_access_token("42"))

    assert payload is not None
    assert payload["sub"] == "42"


@pytest.mark.parametrize(
    "claims",
    [
        {"sub": "42", "exp": datetime.now(UTC) - timedelta(seconds=1)},  # expired
        {"sub": "42"},  # no expiry
        {"exp": datetime.now(UTC) + timedelta(minutes=5)},  # no subject
    ],
)
def test_invalid_claims_are_rejected(claims: dict[str, object]) -> None:
    token = jwt.encode(claims, get_settings().secret_key, algorithm=ALGORITHM)

    assert decode_access_token(token) is None


def test_token_signed_with_another_key_is_rejected() -> None:
    forged = jwt.encode(
        {"sub": "1", "exp": datetime.now(UTC) + timedelta(minutes=5)}, "attacker-key" * 4, algorithm=ALGORITHM
    )

    assert decode_access_token(forged) is None
