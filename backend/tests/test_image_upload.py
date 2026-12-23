from io import BytesIO

import pytest
from fastapi.testclient import TestClient
from PIL import Image
from sqlalchemy.orm import Session

from app.core.config import get_settings
from tests.factories import auth_headers, make_listing, make_user


def _image_bytes(image_format: str, size: tuple[int, int] = (8, 8)) -> bytes:
    buffer = BytesIO()
    Image.new("RGB", size, color=(200, 30, 30)).save(buffer, format=image_format)
    return buffer.getvalue()


def _upload(client: TestClient, db_session: Session, data: bytes, claimed_type: str) -> tuple[int, dict]:
    owner = make_user(db_session)
    listing = make_listing(db_session, owner)
    res = client.post(
        f"/api/listings/{listing.id}/images",
        files={"file": ("photo.jpg", data, claimed_type)},
        headers=auth_headers(owner),
    )
    return res.status_code, res.json()


def test_content_type_is_detected_from_bytes_not_header(client: TestClient, db_session: Session) -> None:
    status, body = _upload(client, db_session, _image_bytes("PNG"), claimed_type="image/jpeg")

    assert status == 200
    assert body["images"][0]["content_type"] == "image/png"
    assert body["images"][0]["url"].endswith(".png")


def test_non_image_with_image_header_is_rejected(client: TestClient, db_session: Session) -> None:
    status, _ = _upload(client, db_session, b"<script>alert(1)</script>", claimed_type="image/png")

    assert status == 400


def test_valid_image_of_disallowed_format_is_rejected(client: TestClient, db_session: Session) -> None:
    status, _ = _upload(client, db_session, _image_bytes("GIF"), claimed_type="image/jpeg")

    assert status == 415


def test_oversized_upload_is_rejected(client: TestClient, db_session: Session, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(get_settings(), "max_image_bytes", 100)

    status, _ = _upload(client, db_session, _image_bytes("PNG", size=(64, 64)), claimed_type="image/png")

    assert status == 413


def test_upload_endpoint_does_not_block_the_event_loop() -> None:
    import inspect

    from app.api.listings import upload_image_multipart

    # Blocking DB and file I/O inside `async def` would stall every request in the process.
    assert not inspect.iscoroutinefunction(upload_image_multipart)
