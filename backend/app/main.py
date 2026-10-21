import json
import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request, Response
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import text

from app.api import admin, auth, catalog, copilot, health, listings, media
from app.core.config import get_settings
from app.core.logging import new_request_id, request_id_ctx, setup_logging
from app.db.session import engine
from app.services.storage import get_storage

setup_logging()
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(_app: FastAPI):
    settings = get_settings()
    # Ensure pgvector extension exists
    try:
        with engine.begin() as conn:
            conn.execute(text("CREATE EXTENSION IF NOT EXISTS vector"))
    except Exception as exc:
        logger.warning(json.dumps({"event": "pgvector_extension", "error": str(exc)}))
    try:
        get_storage().ensure_bucket()
    except Exception as exc:
        logger.warning(json.dumps({"event": "minio_bucket", "error": str(exc)}))
    logger.info(json.dumps({"event": "startup", "env": settings.app_env}))
    yield


app = FastAPI(title="Auto Nexa API", version="1.0.0", lifespan=lifespan)
settings = get_settings()
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.middleware("http")
async def request_id_middleware(request: Request, call_next) -> Response:
    rid = request.headers.get("X-Request-ID") or new_request_id()
    token = request_id_ctx.set(rid)
    try:
        response = await call_next(request)
        response.headers["X-Request-ID"] = rid
        return response
    finally:
        request_id_ctx.reset(token)


app.include_router(health.router)
app.include_router(auth.router, prefix="/api")
app.include_router(listings.router, prefix="/api")
app.include_router(catalog.router, prefix="/api")
app.include_router(media.router, prefix="/api")
app.include_router(copilot.router, prefix="/api")
app.include_router(admin.router, prefix="/api")
