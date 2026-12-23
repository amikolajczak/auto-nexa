from fastapi import APIRouter, Query

from app.api.errors import ApiError, ErrorCode
from app.catalog.loader import catalog_options, list_generations, list_makes, list_models

router = APIRouter(prefix="/catalog", tags=["catalog"])


@router.get("/makes")
def get_makes() -> dict:
    return {"items": list_makes()}


@router.get("/models")
def get_models(make: str = Query(..., min_length=1)) -> dict:
    items = list_models(make)
    if not items:
        raise ApiError(404, ErrorCode.UNKNOWN_MAKE, "Unknown make")
    return {"items": items}


@router.get("/generations")
def get_generations(
    make: str = Query(..., min_length=1),
    model: str = Query(..., min_length=1),
) -> dict:
    items = list_generations(make, model)
    if not items:
        raise ApiError(404, ErrorCode.UNKNOWN_MODEL, "Unknown make/model")
    return {"items": items}


@router.get("/options")
def get_options() -> dict:
    return catalog_options()
