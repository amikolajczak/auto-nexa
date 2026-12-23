from fastapi import APIRouter, Depends
from fastapi.responses import FileResponse

from app.api.errors import ApiError, ErrorCode
from app.services.storage import LocalStorageService, StorageService, get_storage

router = APIRouter(prefix="/media", tags=["media"])


@router.get("/{object_key:path}")
def get_media(object_key: str, storage: StorageService = Depends(get_storage)) -> FileResponse:
    if not isinstance(storage, LocalStorageService):
        raise ApiError(404, ErrorCode.FILE_NOT_FOUND, "Local media endpoint unused for S3 backend")
    path = storage.resolve_local_path(object_key)
    if path is None:
        raise ApiError(404, ErrorCode.FILE_NOT_FOUND, "File not found")
    return FileResponse(path, media_type=storage.content_type_for(object_key))
