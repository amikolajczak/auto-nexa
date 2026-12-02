from sqlalchemy import Select, func, or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, selectinload

from app.catalog.constants import EQUIPMENT_LEGACY_MAP, normalize_equipment
from app.core.logging import get_logger
from app.domain.enums import ListingStatus
from app.models.listing import Listing, ListingImage
from app.schemas.listing import ListingCreate, ListingFilters, ListingOut, ListingUpdate
from app.services.storage import StorageService

logger = get_logger(__name__)

# Allowed public list sort keys: "{field}_{asc|desc}"
_SORT_COLUMNS = {
    "price": Listing.price,
    "year": Listing.year,
    "mileage": Listing.mileage,
    "created_at": Listing.created_at,
}
DEFAULT_SORT = "created_at_desc"


def parse_sort(sort: str | None) -> tuple:
    """Return SQLAlchemy order_by clauses for a sort key."""
    raw = (sort or DEFAULT_SORT).strip().lower()
    if "_" not in raw:
        raw = DEFAULT_SORT
    field, _, direction = raw.rpartition("_")
    col = _SORT_COLUMNS.get(field)
    if col is None or direction not in ("asc", "desc"):
        col = _SORT_COLUMNS["created_at"]
        direction = "desc"
    primary = col.asc() if direction == "asc" else col.desc()
    # Stable tie-breaker
    return primary, Listing.id.desc()


def _equipment_aliases(item: str) -> list[str]:
    mapped = EQUIPMENT_LEGACY_MAP.get(item, item)
    aliases = {mapped, item}
    for legacy, modern in EQUIPMENT_LEGACY_MAP.items():
        if modern == mapped:
            aliases.add(legacy)
    return list(aliases)


def _base_query() -> Select:
    return select(Listing).options(selectinload(Listing.images)).where(Listing.status == ListingStatus.ACTIVE)


# Matching rules per ListingFilters field. Fields not listed here match exactly (enums,
# voivodeship, seats, doors); `*_min` / `*_max` are inclusive bounds on the column of that name.
_CASE_INSENSITIVE = {"make", "model", "generation", "first_registration_country", "current_registration_country"}
_SUBSTRING = {"title", "city", "color", "vin", "plate_number"}


def apply_filters(stmt: Select, filters: ListingFilters) -> Select:
    # Only filter fields: subclasses such as ListingSearchParams also carry paging and ordering.
    for name, value in filters.model_dump(include=set(ListingFilters.model_fields), exclude_none=True).items():
        if name == "equipment":
            for item in value:  # has every requested item; legacy codes count as their successors
                aliases = _equipment_aliases(item)
                stmt = stmt.where(or_(*[Listing.equipment.contains([alias]) for alias in aliases]))
            continue
        if name.endswith(("_min", "_max")):
            column = getattr(Listing, name[:-4])
            stmt = stmt.where(column >= value if name.endswith("_min") else column <= value)
            continue
        column = getattr(Listing, name)
        if name in _CASE_INSENSITIVE:
            stmt = stmt.where(func.lower(column) == value.lower())
        elif name in _SUBSTRING:
            # autoescape: a user-typed % or _ is a literal character, not a wildcard
            stmt = stmt.where(column.icontains(value, autoescape=True))
        else:
            stmt = stmt.where(column == value)
    return stmt


def list_listings(
    db: Session,
    filters: ListingFilters,
    *,
    page: int = 1,
    page_size: int = 20,
    sort: str | None = None,
) -> tuple[list[Listing], int]:
    active = select(func.count()).select_from(Listing).where(Listing.status == ListingStatus.ACTIVE)
    total = db.scalar(apply_filters(active, filters)) or 0
    stmt = apply_filters(_base_query(), filters).order_by(*parse_sort(sort))
    stmt = stmt.offset((page - 1) * page_size).limit(page_size)
    items = list(db.scalars(stmt).unique().all())
    return items, total


def get_listing(db: Session, listing_id: int) -> Listing | None:
    stmt = select(Listing).options(selectinload(Listing.images)).where(Listing.id == listing_id)
    return db.scalars(stmt).first()


def list_owner_listings(db: Session, owner_id: int) -> list[Listing]:
    stmt = (
        select(Listing)
        .options(selectinload(Listing.images))
        .where(Listing.owner_id == owner_id)
        .order_by(Listing.created_at.desc())
    )
    return list(db.scalars(stmt).unique().all())


def delete_listing(db: Session, listing: Listing) -> None:
    db.delete(listing)
    db.commit()


def create_listing(
    db: Session,
    owner_id: int,
    data: ListingCreate,
    *,
    contact_first_name: str,
    contact_phone: str,
) -> Listing:
    payload = data.model_dump()
    payload["equipment"] = normalize_equipment(payload.get("equipment"))
    listing = Listing(
        owner_id=owner_id,
        contact_first_name=contact_first_name.strip() or "Sprzedawca",
        contact_phone=contact_phone.strip(),
        **payload,
    )
    db.add(listing)
    _commit(db)
    db.refresh(listing)
    return get_listing(db, listing.id)  # type: ignore[return-value]


def update_listing(db: Session, listing: Listing, data: ListingUpdate) -> Listing:
    """Apply a partial update, validating the resulting listing as a whole.

    Field-level checks on the patch alone miss cross-field rules: switching `fuel` to
    electric while a displacement is stored would be valid field by field but not as a
    listing. Raises pydantic.ValidationError for an inconsistent result.
    """
    patch = data.model_dump(exclude_unset=True)
    status = patch.pop("status", None)
    current = {field: getattr(listing, field) for field in ListingCreate.model_fields}
    merged = ListingCreate.model_validate({**current, **patch})
    for field in patch:
        value = getattr(merged, field)
        setattr(listing, field, normalize_equipment(value) if field == "equipment" else value)
    if status is not None:
        listing.status = status
    _commit(db)
    return get_listing(db, listing.id)  # type: ignore[return-value]


class DuplicateActiveVin(Exception):
    """Another active listing already has this VIN (unique index uq_listings_active_vin)."""


def _commit(db: Session) -> None:
    """Commit, translating known constraint violations into domain errors.

    The database decides uniqueness: a check-then-insert in Python would race with a
    concurrent request for the same vehicle.
    """
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        if getattr(getattr(exc.orig, "diag", None), "constraint_name", None) == "uq_listings_active_vin":
            raise DuplicateActiveVin from exc
        raise


def add_image(
    db: Session,
    listing: Listing,
    *,
    object_key: str,
    content_type: str,
    is_primary: bool = False,
) -> ListingImage:
    if is_primary:
        for img in listing.images:
            img.is_primary = False
    image = ListingImage(
        listing_id=listing.id,
        object_key=object_key,
        content_type=content_type,
        sort_order=len(listing.images),
        is_primary=is_primary or len(listing.images) == 0,
    )
    db.add(image)
    db.commit()
    db.refresh(image)
    return image


def delete_image(db: Session, listing: Listing, image_id: int, storage: StorageService) -> Listing | None:
    image = next((img for img in listing.images if img.id == image_id), None)
    if not image:
        return None
    was_primary = image.is_primary
    try:
        storage.delete_object(image.object_key)
    except Exception:
        # The DB row is the source of truth; an orphaned object is cleaned up later
        # rather than blocking the user's delete.
        logger.warning("image_object_delete_failed", key=image.object_key, exc_info=True)
    db.delete(image)
    db.commit()
    refreshed = get_listing(db, listing.id)
    if refreshed and was_primary and refreshed.images:
        refreshed.images[0].is_primary = True
        db.commit()
        refreshed = get_listing(db, listing.id)
    return refreshed


def to_listing_out(listing: Listing, storage: StorageService) -> ListingOut:
    """Public representation; image URLs depend on the storage backend, passed as context."""
    return ListingOut.model_validate(listing, from_attributes=True, context={"storage": storage})
