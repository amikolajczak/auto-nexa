from fastapi import APIRouter
from sqlalchemy import text

from app.db.session import engine
from app.services.redis_client import redis_health
from app.services.storage import get_storage

router = APIRouter(tags=["health"])


@router.get("/health")
def health() -> dict:
    db_ok = False
    try:
        with engine.connect() as conn:
            conn.execute(text("SELECT 1"))
            db_ok = True
    except Exception:
        db_ok = False

    storage_ok = False
    try:
        storage_ok = get_storage().health()
    except Exception:
        storage_ok = False

    redis_ok = redis_health()
    status = "ok" if db_ok and storage_ok and redis_ok else "degraded"
    return {
        "status": status,
        "db": db_ok,
        "storage": storage_ok,
        "redis": redis_ok,
    }
