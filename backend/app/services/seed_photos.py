"""Photos of the seeded demo listings, kept in step with the files in assets/seed_cars.

The seed creates its listings once. Without this, a deployment seeded earlier would keep its
old pictures for good, because the seed skips listings that already exist. Seed images carry
the `seed_` prefix in their object key; images an owner uploads never do, and a listing with
any of those is left as it is.
"""

from __future__ import annotations

from collections.abc import Sequence
from pathlib import Path, PurePosixPath

from sqlalchemy.orm import Session

from app.models.listing import Listing, ListingImage
from app.services.storage import StorageService

SEED_PREFIX = "seed_"


def seed_photo_key(listing_id: int, photo: Path) -> str:
    return f"listings/{listing_id}/{SEED_PREFIX}{photo.name}"


def is_seed_image(image: ListingImage) -> bool:
    return PurePosixPath(image.object_key).name.startswith(SEED_PREFIX)


def sync_seed_photos(db: Session, storage: StorageService, listing: Listing, photos: Sequence[Path]) -> bool:
    """Make a seeded listing show exactly `photos`, the first as primary.

    Returns whether anything changed. Nothing changes when the listing already shows these
    photos, when there are none to show, or when its owner has uploaded images of their own.
    """
    current = sorted(listing.images, key=lambda image: image.sort_order)
    wanted = [seed_photo_key(listing.id, photo) for photo in photos]
    if not photos or any(not is_seed_image(image) for image in current):
        return False
    if [image.object_key for image in current] == wanted:
        return False

    for image in current:
        storage.delete_object(image.object_key)
        db.delete(image)
    db.flush()
    for order, (photo, key) in enumerate(zip(photos, wanted, strict=True)):
        storage.put_bytes(key, photo.read_bytes(), "image/jpeg")
        db.add(
            ListingImage(
                listing_id=listing.id,
                object_key=key,
                content_type="image/jpeg",
                sort_order=order,
                is_primary=order == 0,
            )
        )
    db.flush()
    db.expire(listing, ["images"])
    return True
