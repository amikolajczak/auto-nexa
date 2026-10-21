"""Replace listing images with local stock photos from assets/seed_cars/{Make_Model}/."""

from __future__ import annotations

import logging
import sys
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.orm import selectinload

_root = Path(__file__).resolve().parents[1]
_backend = _root / "backend"
sys.path.insert(0, str(_backend if _backend.exists() else _root))

from app.db.session import SessionLocal  # noqa: E402
from app.models.listing import Listing, ListingImage  # noqa: E402
from app.services.storage import get_storage  # noqa: E402

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("refresh_images")


def _assets_root() -> Path:
    # Docker: /app/assets mounted; local: repo/assets
    for candidate in (Path("/app/assets/seed_cars"), _root / "assets" / "seed_cars"):
        if candidate.is_dir():
            return candidate
    return _root / "assets" / "seed_cars"


def _photos_for(make: str, model: str) -> list[Path]:
    root = _assets_root()
    folder = root / f"{make}_{model}"
    if not folder.is_dir():
        # case-insensitive match
        for child in root.iterdir() if root.is_dir() else []:
            if child.is_dir() and child.name.lower() == f"{make}_{model}".lower():
                folder = child
                break
    if not folder.is_dir():
        return []
    return sorted(folder.glob("*.jpg")) + sorted(folder.glob("*.jpeg")) + sorted(folder.glob("*.png"))


def main() -> None:
    storage = get_storage()
    storage.ensure_bucket()
    db = SessionLocal()
    try:
        listings = list(
            db.scalars(select(Listing).options(selectinload(Listing.images)).order_by(Listing.id)).unique().all()
        )
        logger.info("Refreshing images for %s listings from %s", len(listings), _assets_root())
        for listing in listings:
            files = _photos_for(listing.make, listing.model)
            if not files:
                logger.error("No local photos for %s %s", listing.make, listing.model)
                continue

            for img in list(listing.images):
                try:
                    storage.delete_object(img.object_key)
                except Exception as exc:
                    logger.warning("delete storage %s: %s", img.object_key, exc)
                db.delete(img)
            db.flush()

            for idx, path in enumerate(files[:5]):
                data = path.read_bytes()
                ctype = "image/jpeg" if path.suffix.lower() in {".jpg", ".jpeg"} else "image/png"
                key = storage.build_object_key(listing.id, f"{path.stem}{path.suffix}")
                storage.put_bytes(key, data, ctype)
                db.add(
                    ListingImage(
                        listing_id=listing.id,
                        object_key=key,
                        content_type=ctype,
                        sort_order=idx,
                        is_primary=idx == 0,
                    )
                )
            logger.info(
                "Listing %s %s %s → %s photos",
                listing.id,
                listing.make,
                listing.model,
                min(len(files), 5),
            )
        db.commit()
        logger.info("Done")
    finally:
        db.close()


if __name__ == "__main__":
    main()
