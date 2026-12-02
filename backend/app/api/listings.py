from datetime import date
from decimal import Decimal

from fastapi import APIRouter, Depends, File, HTTPException, Query, UploadFile, status
from fastapi.exceptions import RequestValidationError
from pydantic import ValidationError
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.core.config import get_settings
from app.db.session import get_db
from app.models.user import User
from app.schemas.listing import (
    ConfirmImageRequest,
    ListingCreate,
    ListingListResponse,
    ListingOut,
    ListingUpdate,
    PresignRequest,
    PresignResponse,
)
from app.services import listings as listing_service
from app.services.images import InvalidImage, detect_image_type
from app.services.storage import StorageService, get_storage

router = APIRouter(prefix="/listings", tags=["listings"])


@router.get("", response_model=ListingListResponse)
def list_listings(
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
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
    equipment: list[str] | None = Query(default=None),
    sort: str | None = Query(
        default=None,
        description="Sort key: price|year|mileage|created_at + _asc|_desc (default created_at_desc)",
    ),
    db: Session = Depends(get_db),
    storage: StorageService = Depends(get_storage),
) -> ListingListResponse:
    items, total = listing_service.list_listings(
        db,
        page=page,
        page_size=page_size,
        sort=sort,
        make=make,
        model=model,
        generation=generation,
        year_min=year_min,
        year_max=year_max,
        price_min=price_min,
        price_max=price_max,
        fuel=fuel,
        mileage_min=mileage_min,
        mileage_max=mileage_max,
        engine_capacity_cc_min=engine_capacity_cc_min,
        engine_capacity_cc_max=engine_capacity_cc_max,
        engine_power_hp_min=engine_power_hp_min,
        engine_power_hp_max=engine_power_hp_max,
        transmission=transmission,
        drivetrain=drivetrain,
        body_type=body_type,
        vin=vin,
        plate_number=plate_number,
        first_registration_date_min=first_registration_date_min,
        first_registration_date_max=first_registration_date_max,
        first_registration_country=first_registration_country,
        current_registration_country=current_registration_country,
        vehicle_condition=vehicle_condition,
        damage_status=damage_status,
        steering=steering,
        seller_type=seller_type,
        offer_type=offer_type,
        city=city,
        voivodeship=voivodeship,
        title=title,
        color=color,
        seats=seats,
        doors=doors,
        equipment=equipment,
    )
    return ListingListResponse(
        items=[ListingOut.model_validate(listing_service.serialize_listing(i, storage)) for i in items],
        total=total,
        page=page,
        page_size=page_size,
    )


@router.get("/mine", response_model=ListingListResponse)
def list_my_listings(
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
    storage: StorageService = Depends(get_storage),
) -> ListingListResponse:
    items = listing_service.list_owner_listings(db, user.id)
    return ListingListResponse(
        items=[ListingOut.model_validate(listing_service.serialize_listing(i, storage)) for i in items],
        total=len(items),
        page=1,
        page_size=len(items) or 1,
    )


@router.get("/{listing_id}", response_model=ListingOut)
def get_listing(
    listing_id: int,
    db: Session = Depends(get_db),
    storage: StorageService = Depends(get_storage),
) -> ListingOut:
    listing = listing_service.get_listing(db, listing_id)
    if not listing:
        raise HTTPException(status_code=404, detail="Listing not found")
    return ListingOut.model_validate(listing_service.serialize_listing(listing, storage))


@router.delete("/{listing_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_listing(
    listing_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> None:
    listing = listing_service.get_listing(db, listing_id)
    if not listing:
        raise HTTPException(status_code=404, detail="Listing not found")
    if listing.owner_id != user.id:
        raise HTTPException(status_code=403, detail="Not your listing")
    listing_service.delete_listing(db, listing)


@router.post("", response_model=ListingOut, status_code=status.HTTP_201_CREATED)
def create_listing(
    body: ListingCreate,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
    storage: StorageService = Depends(get_storage),
) -> ListingOut:
    try:
        listing = listing_service.create_listing(
            db,
            user.id,
            body,
            contact_first_name=user.first_name,
            contact_phone=user.phone,
        )
    except listing_service.DuplicateActiveVin as exc:
        raise _duplicate_vin() from exc
    return ListingOut.model_validate(listing_service.serialize_listing(listing, storage))


def _duplicate_vin() -> HTTPException:
    return HTTPException(status_code=status.HTTP_409_CONFLICT, detail="An active listing with this VIN already exists")


@router.patch("/{listing_id}", response_model=ListingOut)
def update_listing(
    listing_id: int,
    body: ListingUpdate,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
    storage: StorageService = Depends(get_storage),
) -> ListingOut:
    listing = listing_service.get_listing(db, listing_id)
    if not listing:
        raise HTTPException(status_code=404, detail="Listing not found")
    if listing.owner_id != user.id:
        raise HTTPException(status_code=403, detail="Not your listing")
    try:
        listing = listing_service.update_listing(db, listing, body)
    except ValidationError as exc:
        # Same 422 shape as request-body validation; the patch made the listing inconsistent.
        raise RequestValidationError(exc.errors(include_url=False, include_context=False)) from exc
    except listing_service.DuplicateActiveVin as exc:
        raise _duplicate_vin() from exc
    return ListingOut.model_validate(listing_service.serialize_listing(listing, storage))


@router.post("/{listing_id}/images/presign", response_model=PresignResponse)
def presign_image(
    listing_id: int,
    body: PresignRequest,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
    storage: StorageService = Depends(get_storage),
) -> PresignResponse:
    settings = get_settings()
    if body.content_type not in settings.allowed_image_type_list:
        raise HTTPException(status_code=400, detail=f"Unsupported content type: {body.content_type}")
    listing = listing_service.get_listing(db, listing_id)
    if not listing:
        raise HTTPException(status_code=404, detail="Listing not found")
    if listing.owner_id != user.id:
        raise HTTPException(status_code=403, detail="Not your listing")
    if len(listing.images) >= settings.max_images_per_listing:
        raise HTTPException(status_code=400, detail="Image limit reached")
    key = storage.build_object_key(listing_id, body.content_type)
    try:
        upload_url = storage.presign_put(key, body.content_type)
    except NotImplementedError as exc:
        raise HTTPException(
            status_code=400,
            detail="Presigned upload requires STORAGE_BACKEND=s3; use multipart POST /images instead",
        ) from exc
    return PresignResponse(upload_url=upload_url, object_key=key, public_url=storage.public_url(key))


@router.post("/{listing_id}/images/confirm", response_model=ListingOut)
def confirm_image(
    listing_id: int,
    body: ConfirmImageRequest,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
    storage: StorageService = Depends(get_storage),
) -> ListingOut:
    settings = get_settings()
    listing = listing_service.get_listing(db, listing_id)
    if not listing:
        raise HTTPException(status_code=404, detail="Listing not found")
    if listing.owner_id != user.id:
        raise HTTPException(status_code=403, detail="Not your listing")
    if len(listing.images) >= settings.max_images_per_listing:
        raise HTTPException(status_code=400, detail="Image limit reached")
    if not body.object_key.startswith(f"listings/{listing_id}/"):
        raise HTTPException(status_code=400, detail="Invalid object key")
    listing_service.add_image(
        db,
        listing,
        object_key=body.object_key,
        content_type=body.content_type,
        is_primary=body.is_primary,
    )
    listing = listing_service.get_listing(db, listing_id)
    return ListingOut.model_validate(listing_service.serialize_listing(listing, storage))  # type: ignore[arg-type]


@router.post("/{listing_id}/images", response_model=ListingOut)
async def upload_image_multipart(
    listing_id: int,
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
    storage: StorageService = Depends(get_storage),
) -> ListingOut:
    settings = get_settings()
    listing = listing_service.get_listing(db, listing_id)
    if not listing:
        raise HTTPException(status_code=404, detail="Listing not found")
    if listing.owner_id != user.id:
        raise HTTPException(status_code=403, detail="Not your listing")
    if len(listing.images) >= settings.max_images_per_listing:
        raise HTTPException(status_code=400, detail="Image limit reached")
    # Read at most one byte past the limit: enough to detect an oversized file without
    # loading it into memory. (The request body itself is capped at the reverse proxy.)
    data = await file.read(settings.max_image_bytes + 1)
    if len(data) > settings.max_image_bytes:
        raise HTTPException(status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE, detail="File too large")
    try:
        content_type = detect_image_type(data)
    except InvalidImage as exc:
        raise HTTPException(status_code=400, detail="File is not a valid image") from exc
    if content_type not in settings.allowed_image_type_list:
        raise HTTPException(
            status_code=status.HTTP_415_UNSUPPORTED_MEDIA_TYPE, detail=f"Unsupported image type: {content_type}"
        )
    key = storage.build_object_key(listing_id, content_type)
    storage.put_bytes(key, data, content_type)
    listing_service.add_image(db, listing, object_key=key, content_type=content_type, is_primary=False)
    listing = listing_service.get_listing(db, listing_id)
    return ListingOut.model_validate(listing_service.serialize_listing(listing, storage))  # type: ignore[arg-type]


@router.delete("/{listing_id}/images/{image_id}", response_model=ListingOut)
def delete_listing_image(
    listing_id: int,
    image_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
    storage: StorageService = Depends(get_storage),
) -> ListingOut:
    listing = listing_service.get_listing(db, listing_id)
    if not listing:
        raise HTTPException(status_code=404, detail="Listing not found")
    if listing.owner_id != user.id:
        raise HTTPException(status_code=403, detail="Not your listing")
    updated = listing_service.delete_image(db, listing, image_id, storage)
    if not updated:
        raise HTTPException(status_code=404, detail="Image not found")
    return ListingOut.model_validate(listing_service.serialize_listing(updated, storage))
