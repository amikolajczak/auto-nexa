from typing import Annotated

from fastapi import APIRouter, Depends, File, Query, UploadFile, status
from fastapi.exceptions import RequestValidationError
from pydantic import ValidationError
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.api.errors import ApiError, ErrorCode
from app.core.config import get_settings
from app.db.session import get_db
from app.models.user import User
from app.schemas.listing import (
    ConfirmImageRequest,
    ListingCreate,
    ListingListResponse,
    ListingOut,
    ListingSearchParams,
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
    params: Annotated[ListingSearchParams, Query()],
    db: Session = Depends(get_db),
    storage: StorageService = Depends(get_storage),
) -> ListingListResponse:
    items, total = listing_service.list_listings(
        db, params, page=params.page, page_size=params.page_size, sort=params.sort
    )
    return ListingListResponse(
        items=[listing_service.to_listing_out(item, storage) for item in items],
        total=total,
        page=params.page,
        page_size=params.page_size,
    )


@router.get("/mine", response_model=ListingListResponse)
def list_my_listings(
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
    storage: StorageService = Depends(get_storage),
) -> ListingListResponse:
    items = listing_service.list_owner_listings(db, user.id)
    return ListingListResponse(
        items=[listing_service.to_listing_out(item, storage) for item in items],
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
        raise ApiError(404, ErrorCode.LISTING_NOT_FOUND, "Listing not found")
    return listing_service.to_listing_out(listing, storage)


@router.delete("/{listing_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_listing(
    listing_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> None:
    listing = listing_service.get_listing(db, listing_id)
    if not listing:
        raise ApiError(404, ErrorCode.LISTING_NOT_FOUND, "Listing not found")
    if listing.owner_id != user.id:
        raise ApiError(403, ErrorCode.NOT_YOUR_LISTING, "Not your listing")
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
    return listing_service.to_listing_out(listing, storage)


def _duplicate_vin() -> ApiError:
    return ApiError(
        status.HTTP_409_CONFLICT, ErrorCode.VIN_ALREADY_LISTED, "An active listing with this VIN already exists"
    )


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
        raise ApiError(404, ErrorCode.LISTING_NOT_FOUND, "Listing not found")
    if listing.owner_id != user.id:
        raise ApiError(403, ErrorCode.NOT_YOUR_LISTING, "Not your listing")
    try:
        listing = listing_service.update_listing(db, listing, body)
    except ValidationError as exc:
        # Same 422 shape as request-body validation; the patch made the listing inconsistent.
        raise RequestValidationError(exc.errors(include_url=False)) from exc
    except listing_service.DuplicateActiveVin as exc:
        raise _duplicate_vin() from exc
    return listing_service.to_listing_out(listing, storage)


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
        raise ApiError(400, ErrorCode.IMAGE_TYPE_UNSUPPORTED, f"Unsupported image type: {body.content_type}")
    listing = listing_service.get_listing(db, listing_id)
    if not listing:
        raise ApiError(404, ErrorCode.LISTING_NOT_FOUND, "Listing not found")
    if listing.owner_id != user.id:
        raise ApiError(403, ErrorCode.NOT_YOUR_LISTING, "Not your listing")
    if len(listing.images) >= settings.max_images_per_listing:
        raise ApiError(400, ErrorCode.IMAGE_LIMIT_REACHED, "Image limit reached")
    key = storage.build_object_key(listing_id, body.content_type)
    try:
        upload_url = storage.presign_put(key, body.content_type)
    except NotImplementedError as exc:
        raise ApiError(
            400,
            ErrorCode.PRESIGNED_UPLOAD_UNAVAILABLE,
            "Presigned upload requires STORAGE_BACKEND=s3; use multipart POST /images instead",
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
        raise ApiError(404, ErrorCode.LISTING_NOT_FOUND, "Listing not found")
    if listing.owner_id != user.id:
        raise ApiError(403, ErrorCode.NOT_YOUR_LISTING, "Not your listing")
    if len(listing.images) >= settings.max_images_per_listing:
        raise ApiError(400, ErrorCode.IMAGE_LIMIT_REACHED, "Image limit reached")
    if not body.object_key.startswith(f"listings/{listing_id}/"):
        raise ApiError(400, ErrorCode.UPLOAD_KEY_INVALID, "Invalid object key")
    listing_service.add_image(
        db,
        listing,
        object_key=body.object_key,
        content_type=body.content_type,
        is_primary=body.is_primary,
    )
    db.refresh(listing)  # reload images added by this request
    return listing_service.to_listing_out(listing, storage)


@router.post("/{listing_id}/images", response_model=ListingOut)
# Plain `def`: the body does blocking database, Pillow and file I/O. FastAPI runs sync endpoints
# in a thread pool; as `async def` this blocked the event loop, stalling every other request.
def upload_image_multipart(
    listing_id: int,
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
    storage: StorageService = Depends(get_storage),
) -> ListingOut:
    settings = get_settings()
    listing = listing_service.get_listing(db, listing_id)
    if not listing:
        raise ApiError(404, ErrorCode.LISTING_NOT_FOUND, "Listing not found")
    if listing.owner_id != user.id:
        raise ApiError(403, ErrorCode.NOT_YOUR_LISTING, "Not your listing")
    if len(listing.images) >= settings.max_images_per_listing:
        raise ApiError(400, ErrorCode.IMAGE_LIMIT_REACHED, "Image limit reached")
    # Read at most one byte past the limit: enough to detect an oversized file without
    # loading it into memory. (The request body itself is capped at the reverse proxy.)
    data = file.file.read(settings.max_image_bytes + 1)
    if len(data) > settings.max_image_bytes:
        raise ApiError(status.HTTP_413_REQUEST_ENTITY_TOO_LARGE, ErrorCode.IMAGE_TOO_LARGE, "File too large")
    try:
        content_type = detect_image_type(data)
    except InvalidImage as exc:
        raise ApiError(400, ErrorCode.IMAGE_INVALID, "File is not a valid image") from exc
    if content_type not in settings.allowed_image_type_list:
        raise ApiError(
            status.HTTP_415_UNSUPPORTED_MEDIA_TYPE,
            ErrorCode.IMAGE_TYPE_UNSUPPORTED,
            f"Unsupported image type: {content_type}",
        )
    key = storage.build_object_key(listing_id, content_type)
    storage.put_bytes(key, data, content_type)
    listing_service.add_image(db, listing, object_key=key, content_type=content_type, is_primary=False)
    db.refresh(listing)  # reload images added by this request
    return listing_service.to_listing_out(listing, storage)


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
        raise ApiError(404, ErrorCode.LISTING_NOT_FOUND, "Listing not found")
    if listing.owner_id != user.id:
        raise ApiError(403, ErrorCode.NOT_YOUR_LISTING, "Not your listing")
    updated = listing_service.delete_image(db, listing, image_id, storage)
    if not updated:
        raise ApiError(404, ErrorCode.IMAGE_NOT_FOUND, "Image not found")
    return listing_service.to_listing_out(updated, storage)
