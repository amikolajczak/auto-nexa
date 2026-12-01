from collections.abc import Iterator
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.services.storage import InvalidObjectKey, LocalStorageService, StorageService, get_storage


@pytest.fixture
def storage(tmp_path: Path) -> LocalStorageService:
    root = tmp_path / "uploads"
    (tmp_path / "uploads_private").mkdir()
    (tmp_path / "uploads_private" / "secret.txt").write_text("secret", encoding="utf-8")
    (tmp_path / "outside.txt").write_text("outside", encoding="utf-8")
    service = LocalStorageService(root=root)
    service.put_bytes("listings/1/photo.jpg", b"jpeg-bytes", "image/jpeg")
    return service


@pytest.fixture
def media_client(storage: LocalStorageService) -> Iterator[TestClient]:
    app.dependency_overrides[get_storage] = lambda: storage
    yield TestClient(app)
    app.dependency_overrides.clear()


@pytest.mark.parametrize(
    "key",
    [
        "../outside.txt",
        "../uploads_private/secret.txt",  # sibling sharing the root's name as a prefix
        "listings/../../outside.txt",
    ],
)
def test_keys_outside_root_are_rejected(storage: LocalStorageService, key: str) -> None:
    assert storage.resolve_local_path(key) is None
    with pytest.raises(InvalidObjectKey):
        storage.put_bytes(key, b"x", "image/png")


def test_existing_key_resolves(storage: LocalStorageService) -> None:
    path = storage.resolve_local_path("listings/1/photo.jpg")

    assert path is not None
    assert path.read_bytes() == b"jpeg-bytes"


def test_object_key_ignores_client_filename() -> None:
    key = StorageService().build_object_key(7, "image/png")

    assert key.startswith("listings/7/")
    assert key.endswith(".png")
    assert "/" not in key.removeprefix("listings/7/")


def test_media_endpoint_serves_files_and_404s_on_traversal(media_client: TestClient) -> None:
    ok = media_client.get("/api/media/listings/1/photo.jpg")
    traversal = media_client.get("/api/media/..%2Fuploads_private%2Fsecret.txt")

    assert ok.status_code == 200
    assert ok.headers["content-type"] == "image/jpeg"
    assert traversal.status_code == 404
