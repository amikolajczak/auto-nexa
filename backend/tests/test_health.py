from fastapi.testclient import TestClient

from app.main import app


def test_health_endpoint_shape():
    client = TestClient(app)
    # May be degraded without infra; must return JSON with keys
    res = client.get("/health")
    assert res.status_code == 200
    body = res.json()
    assert "status" in body
    assert "db" in body
    assert "storage" in body
    assert "redis" in body
