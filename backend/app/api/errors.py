"""Stable error codes for API responses (ADR 0012).

Every error this API raises on purpose carries a machine-readable `code` next to the English
`detail`: `{"detail": "Listing not found", "code": "listing_not_found"}`. Clients translate
the code into the user's language and fall back to `detail` for codes they do not know yet.
Validation errors (422) carry codes too, as the `type` of each issue: pydantic's own types,
and app.schemas.rules.ValidationCode for the rules written in this code base.

Codes are part of the API contract: rename one only together with every client.
"""

from enum import StrEnum

from fastapi import HTTPException, Request
from fastapi.responses import JSONResponse


class ErrorCode(StrEnum):
    # Authentication and accounts
    NOT_AUTHENTICATED = "not_authenticated"
    INVALID_TOKEN = "invalid_token"
    USER_NOT_FOUND = "user_not_found"
    ADMIN_REQUIRED = "admin_required"
    EMAIL_TAKEN = "email_taken"
    INVALID_CREDENTIALS = "invalid_credentials"
    EMAIL_NOT_VERIFIED = "email_not_verified"
    VERIFY_LINK_INVALID = "verify_link_invalid"
    VERIFY_LINK_EXPIRED = "verify_link_expired"
    RESET_LINK_INVALID = "reset_link_invalid"
    RESET_LINK_EXPIRED = "reset_link_expired"
    # Catalog
    UNKNOWN_MAKE = "unknown_make"
    UNKNOWN_MODEL = "unknown_model"
    # Listings and images
    LISTING_NOT_FOUND = "listing_not_found"
    NOT_YOUR_LISTING = "not_your_listing"
    VIN_ALREADY_LISTED = "vin_already_listed"
    IMAGE_LIMIT_REACHED = "image_limit_reached"
    IMAGE_TOO_LARGE = "image_too_large"
    IMAGE_INVALID = "image_invalid"
    IMAGE_TYPE_UNSUPPORTED = "image_type_unsupported"
    IMAGE_NOT_FOUND = "image_not_found"
    UPLOAD_KEY_INVALID = "upload_key_invalid"
    PRESIGNED_UPLOAD_UNAVAILABLE = "presigned_upload_unavailable"
    FILE_NOT_FOUND = "file_not_found"
    # Copilot
    RATE_LIMITED = "rate_limited"
    COPILOT_UNAVAILABLE = "copilot_unavailable"
    COPILOT_BAD_OUTPUT = "copilot_bad_output"
    COPILOT_FAILED = "copilot_failed"
    # Operations
    KNOWLEDGE_DIR_MISSING = "knowledge_dir_missing"


class ApiError(HTTPException):
    """An HTTP error with a stable code; rendered as {"detail": ..., "code": ...}."""

    def __init__(self, status_code: int, code: ErrorCode, detail: str, headers: dict[str, str] | None = None) -> None:
        super().__init__(status_code=status_code, detail=detail, headers=headers)
        self.code = code


async def api_error_handler(request: Request, exc: Exception) -> JSONResponse:
    assert isinstance(exc, ApiError)
    return JSONResponse(
        status_code=exc.status_code, content={"detail": exc.detail, "code": exc.code}, headers=exc.headers
    )
