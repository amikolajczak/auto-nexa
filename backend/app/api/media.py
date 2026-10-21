from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import FileResponse

from app.services.storage import LocalStorageService, StorageService, get_storage

router = APIRouter(prefix="/media", tags=["media"])


@router.get("/{object_key:path}")
def get_media(object_key: str, storage: StorageService = Depends(get_storage)) -> FileResponse:
    if not isinstance(storage, LocalStorageService):
        raise HTTPException(status_code=404, detail="Local media endpoint unused for S3 backend")
    path = storage.resolve_local_path(object_key)
    if path is None:
        raise HTTPException(status_code=404, detail="File not found")
    return FileResponse(path, media_type=storage.content_type_for(object_key))
