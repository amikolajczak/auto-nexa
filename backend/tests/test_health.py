from collections.abc import Iterator

import pytest
from fastapi.testclient import TestClient

from app.api.health import HealthCheck, get_health_checks
from app.main import app


def _ok() -> bool:
    return True


def _down() -> bool:
    return False


def _raises() -> bool:
    raise ConnectionError("connection refused")


@pytest.fixture
def client() -> Iterator[TestClient]:
    yield TestClient(app)
    app.dependency_overrides.clear()


def _use_checks(checks: dict[str, HealthCheck]) -> None:
    app.dependency_overrides[get_health_checks] = lambda: checks


def test_liveness_does_not_touch_dependencies(client: TestClient) -> None:
    _use_checks({"database": _raises})

    res = client.get("/health/live")

    assert res.status_code == 200
    assert res.json() == {"status": "ok"}


def test_readiness_ok_when_all_dependencies_answer(client: TestClient) -> None:
    _use_checks({"database": _ok, "redis": _ok})

    res = client.get("/health/ready")

    assert res.status_code == 200
    assert res.json() == {"status": "ok", "checks": {"database": True, "redis": True}}


@pytest.mark.parametrize("failing", [_down, _raises])
def test_readiness_returns_503_when_a_dependency_fails(client: TestClient, failing: HealthCheck) -> None:
    _use_checks({"database": _ok, "redis": failing})

    res = client.get("/health/ready")

    assert res.status_code == 503
    assert res.json() == {"status": "degraded", "checks": {"database": True, "redis": False}}


@pytest.mark.parametrize("origin", ["http://localhost:5173", "http://localhost:8080"])
def test_dev_and_production_web_origins_may_call_the_api(client: TestClient, origin: str) -> None:
    res = client.options("/health/live", headers={"Origin": origin, "Access-Control-Request-Method": "GET"})

    assert res.headers.get("access-control-allow-origin") == origin
