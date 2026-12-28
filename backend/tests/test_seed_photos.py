from pathlib import Path

import pytest
from sqlalchemy.orm import Session

from app.models.listing import Listing, ListingImage
from app.services.seed_photos import seed_photo_key, sync_seed_photos
from app.services.storage import LocalStorageService
from tests.factories import make_listing, make_user


@pytest.fixture
def storage(tmp_path: Path) -> LocalStorageService:
    return LocalStorageService(root=tmp_path / "uploads")


@pytest.fixture
def photos(tmp_path: Path) -> list[Path]:
    folder = tmp_path / "Seat_Altea"
    folder.mkdir()
    paths = [folder / "1-exterior.jpg", folder / "2-interior.jpg"]
    for path in paths:
        path.write_bytes(f"jpeg:{path.name}".encode())
    return paths


def _add_image(db: Session, storage: LocalStorageService, listing: Listing, key: str, order: int = 0) -> None:
    storage.put_bytes(key, b"old", "image/jpeg")
    db.add(ListingImage(listing_id=listing.id, object_key=key, content_type="image/jpeg", sort_order=order))
    db.flush()
    db.expire(listing, ["images"])


def _keys(listing: Listing) -> list[str]:
    return [image.object_key for image in sorted(listing.images, key=lambda image: image.sort_order)]


def test_placeholder_is_replaced_by_the_photos_in_order(
    db_session: Session, storage: LocalStorageService, photos: list[Path]
) -> None:
    listing = make_listing(db_session, make_user(db_session))
    placeholder = f"listings/{listing.id}/seed_primary.jpg"
    _add_image(db_session, storage, listing, placeholder)

    assert sync_seed_photos(db_session, storage, listing, photos)

    assert _keys(listing) == [seed_photo_key(listing.id, photo) for photo in photos]
    assert [image.is_primary for image in sorted(listing.images, key=lambda i: i.sort_order)] == [True, False]
    assert storage.resolve_local_path(placeholder) is None  # the old file is gone too
    first = storage.resolve_local_path(seed_photo_key(listing.id, photos[0]))
    assert first is not None and first.read_bytes() == b"jpeg:1-exterior.jpg"


def test_photos_already_in_place_change_nothing(
    db_session: Session, storage: LocalStorageService, photos: list[Path]
) -> None:
    listing = make_listing(db_session, make_user(db_session))
    assert sync_seed_photos(db_session, storage, listing, photos)

    assert not sync_seed_photos(db_session, storage, listing, photos)


def test_images_the_owner_uploaded_are_never_touched(
    db_session: Session, storage: LocalStorageService, photos: list[Path]
) -> None:
    listing = make_listing(db_session, make_user(db_session))
    _add_image(db_session, storage, listing, f"listings/{listing.id}/seed_primary.jpg")
    _add_image(db_session, storage, listing, f"listings/{listing.id}/3f2a9c.jpg", order=1)
    before = _keys(listing)

    assert not sync_seed_photos(db_session, storage, listing, photos)
    assert _keys(listing) == before


def test_without_photos_the_current_images_stay(db_session: Session, storage: LocalStorageService) -> None:
    listing = make_listing(db_session, make_user(db_session))
    _add_image(db_session, storage, listing, f"listings/{listing.id}/seed_primary.jpg")

    assert not sync_seed_photos(db_session, storage, listing, [])
    assert _keys(listing) == [f"listings/{listing.id}/seed_primary.jpg"]
