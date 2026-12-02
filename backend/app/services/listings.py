import logging
from datetime import date
from decimal import Decimal

from sqlalchemy import Select, func, or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, selectinload

from app.catalog.constants import EQUIPMENT_LEGACY_MAP, normalize_equipment
from app.domain.enums import ListingStatus
from app.models.listing import Listing, ListingImage
from app.schemas.listing import ListingCreate, ListingUpdate
from app.services.storage import StorageService

logger = logging.getLogger(__name__)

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


def apply_filters(
    stmt: Select,
    *,
    make: str | None = None,
    model: str | None = None,
    generation: str | None = None,
    year_min: int | None = None,
    year_max: int | None = None,
    price_min: Decimal | None = None,
    price_max: Decimal | None = None,
    fuel: str | None = None,
    mileage_min: int | None = None,
    mileage_max: int | None = None,
    engine_capacity_cc_min: int | None = None,
    engine_capacity_cc_max: int | None = None,
    engine_power_hp_min: int | None = None,
    engine_power_hp_max: int | None = None,
    transmission: str | None = None,
    drivetrain: str | None = None,
    body_type: str | None = None,
    vin: str | None = None,
    plate_number: str | None = None,
    first_registration_date_min: date | None = None,
    first_registration_date_max: date | None = None,
    first_registration_country: str | None = None,
    current_registration_country: str | None = None,
    vehicle_condition: str | None = None,
    damage_status: str | None = None,
    steering: str | None = None,
    seller_type: str | None = None,
    offer_type: str | None = None,
    city: str | None = None,
    voivodeship: str | None = None,
    title: str | None = None,
    color: str | None = None,
    seats: int | None = None,
    doors: int | None = None,
    equipment: list[str] | None = None,
) -> Select:
    if make:
        stmt = stmt.where(func.lower(Listing.make) == make.lower())
    if model:
        stmt = stmt.where(func.lower(Listing.model) == model.lower())
    if generation:
        stmt = stmt.where(func.lower(Listing.generation) == generation.lower())
    if year_min is not None:
        stmt = stmt.where(Listing.year >= year_min)
    if year_max is not None:
        stmt = stmt.where(Listing.year <= year_max)
    if price_min is not None:
        stmt = stmt.where(Listing.price >= price_min)
    if price_max is not None:
        stmt = stmt.where(Listing.price <= price_max)
    if fuel:
        stmt = stmt.where(Listing.fuel == fuel)
    if mileage_min is not None:
        stmt = stmt.where(Listing.mileage >= mileage_min)
    if mileage_max is not None:
        stmt = stmt.where(Listing.mileage <= mileage_max)
    if engine_capacity_cc_min is not None:
        stmt = stmt.where(Listing.engine_capacity_cc >= engine_capacity_cc_min)
    if engine_capacity_cc_max is not None:
        stmt = stmt.where(Listing.engine_capacity_cc <= engine_capacity_cc_max)
    if engine_power_hp_min is not None:
        stmt = stmt.where(Listing.engine_power_hp >= engine_power_hp_min)
    if engine_power_hp_max is not None:
        stmt = stmt.where(Listing.engine_power_hp <= engine_power_hp_max)
    if transmission:
        stmt = stmt.where(Listing.transmission == transmission)
    if drivetrain:
        stmt = stmt.where(Listing.drivetrain == drivetrain)
    if body_type:
        stmt = stmt.where(Listing.body_type == body_type)
    if vin:
        stmt = stmt.where(Listing.vin.icontains(vin, autoescape=True))
    if plate_number:
        stmt = stmt.where(Listing.plate_number.icontains(plate_number, autoescape=True))
    if first_registration_date_min is not None:
        stmt = stmt.where(Listing.first_registration_date >= first_registration_date_min)
    if first_registration_date_max is not None:
        stmt = stmt.where(Listing.first_registration_date <= first_registration_date_max)
    if first_registration_country:
        stmt = stmt.where(func.lower(Listing.first_registration_country) == first_registration_country.lower())
    if current_registration_country:
        stmt = stmt.where(func.lower(Listing.current_registration_country) == current_registration_country.lower())
    if vehicle_condition:
        stmt = stmt.where(Listing.vehicle_condition == vehicle_condition)
    if damage_status:
        stmt = stmt.where(Listing.damage_status == damage_status)
    if steering:
        stmt = stmt.where(Listing.steering == steering)
    if seller_type:
        stmt = stmt.where(Listing.seller_type == seller_type)
    if offer_type:
        stmt = stmt.where(Listing.offer_type == offer_type)
    if city:
        stmt = stmt.where(Listing.city.icontains(city, autoescape=True))
    if voivodeship:
        stmt = stmt.where(Listing.voivodeship == voivodeship)
    if title:
        stmt = stmt.where(Listing.title.icontains(title, autoescape=True))
    if color:
        stmt = stmt.where(Listing.color.icontains(color, autoescape=True))
    if seats is not None:
        stmt = stmt.where(Listing.seats == seats)
    if doors is not None:
        stmt = stmt.where(Listing.doors == doors)
    if equipment:
        for item in equipment:
            aliases = _equipment_aliases(item)
            stmt = stmt.where(or_(*[Listing.equipment.contains([alias]) for alias in aliases]))
    return stmt


def list_listings(
    db: Session,
    *,
    page: int = 1,
    page_size: int = 20,
    sort: str | None = None,
    **filters,
) -> tuple[list[Listing], int]:
    count_stmt = apply_filters(
        select(func.count()).select_from(Listing).where(Listing.status == ListingStatus.ACTIVE), **filters
    )
    total = db.scalar(count_stmt) or 0
    stmt = apply_filters(_base_query(), **filters).order_by(*parse_sort(sort))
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
        logger.warning('"image_object_delete_failed","key":"%s"', image.object_key, exc_info=True)
    db.delete(image)
    db.commit()
    refreshed = get_listing(db, listing.id)
    if refreshed and was_primary and refreshed.images:
        refreshed.images[0].is_primary = True
        db.commit()
        refreshed = get_listing(db, listing.id)
    return refreshed


def serialize_listing(listing: Listing, storage: StorageService) -> dict:
    images = [
        {
            "id": img.id,
            "url": storage.public_url(img.object_key),
            "content_type": img.content_type,
            "sort_order": img.sort_order,
            "is_primary": img.is_primary,
        }
        for img in listing.images
    ]
    return {
        "id": listing.id,
        "owner_id": listing.owner_id,
        "title": listing.title,
        "make": listing.make,
        "model": listing.model,
        "generation": listing.generation,
        "year": listing.year,
        "mileage": listing.mileage,
        "fuel": listing.fuel,
        "engine_capacity_cc": listing.engine_capacity_cc,
        "engine_power_hp": listing.engine_power_hp,
        "transmission": listing.transmission,
        "drivetrain": listing.drivetrain,
        "body_type": listing.body_type,
        "price": listing.price,
        "vin": listing.vin,
        "plate_number": listing.plate_number,
        "first_registration_date": listing.first_registration_date,
        "first_registration_country": listing.first_registration_country,
        "current_registration_country": listing.current_registration_country,
        "vehicle_condition": listing.vehicle_condition,
        "damage_status": listing.damage_status,
        "steering": listing.steering,
        "seller_type": listing.seller_type,
        "offer_type": listing.offer_type,
        "contact_first_name": listing.contact_first_name,
        "contact_phone": listing.contact_phone,
        "city": listing.city,
        "voivodeship": listing.voivodeship,
        "color": listing.color,
        "seats": listing.seats,
        "doors": listing.doors,
        "equipment": normalize_equipment(listing.equipment or []),
        "description": listing.description,
        "status": listing.status,
        "created_at": listing.created_at,
        "updated_at": listing.updated_at,
        "images": images,
    }
