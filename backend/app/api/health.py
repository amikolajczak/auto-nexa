"""Liveness and readiness probes.

- /health/live: the process is up and serving requests. No dependency checks, so a
  database outage does not get healthy API instances restarted.
- /health/ready: every dependency needed to serve traffic answers. Returns 503 when one
  does not, so load balancers and orchestrators can act on the status code alone.
"""

from collections.abc import Callable
from typing import Literal

from fastapi import APIRouter, Depends, Response, status
from pydantic import BaseModel
from sqlalchemy import text

from app.core.logging import get_logger
from app.db.session import engine
from app.services.redis_client import redis_health
from app.services.storage import get_storage

logger = get_logger(__name__)

router = APIRouter(prefix="/health", tags=["health"])

HealthCheck = Callable[[], bool]


class LivenessReport(BaseModel):
    status: Literal["ok"] = "ok"


class ReadinessReport(BaseModel):
    status: Literal["ok", "degraded"]
    checks: dict[str, bool]


def _database_ok() -> bool:
    with engine.connect() as conn:
        conn.execute(text("SELECT 1"))
    return True


def _storage_ok() -> bool:
    return get_storage().health()


def get_health_checks() -> dict[str, HealthCheck]:
    return {"database": _database_ok, "storage": _storage_ok, "redis": redis_health}


def _run(name: str, check: HealthCheck) -> bool:
    try:
        return bool(check())
    except Exception:
        logger.warning("health_check_failed", component=name, exc_info=True)
        return False


@router.get("/live", response_model=LivenessReport)
def live() -> LivenessReport:
    return LivenessReport()


@router.get(
    "/ready",
    response_model=ReadinessReport,
    responses={status.HTTP_503_SERVICE_UNAVAILABLE: {"model": ReadinessReport}},
)
def ready(
    response: Response,
    checks: dict[str, HealthCheck] = Depends(get_health_checks),
) -> ReadinessReport:
    results = {name: _run(name, check) for name, check in checks.items()}
    healthy = all(results.values())
    if not healthy:
        response.status_code = status.HTTP_503_SERVICE_UNAVAILABLE
    return ReadinessReport(status="ok" if healthy else "degraded", checks=results)
