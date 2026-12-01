import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from tests.factories import auth_headers, make_user

ADMIN_ROUTES = [("POST", "/api/admin/reindex"), ("GET", "/api/admin/documents")]


@pytest.mark.parametrize(("method", "path"), ADMIN_ROUTES)
def test_admin_routes_require_authentication(client: TestClient, method: str, path: str) -> None:
    assert client.request(method, path).status_code == 401


@pytest.mark.parametrize(("method", "path"), ADMIN_ROUTES)
def test_admin_routes_reject_regular_users(client: TestClient, db_session: Session, method: str, path: str) -> None:
    user = make_user(db_session)

    assert client.request(method, path, headers=auth_headers(user)).status_code == 403


def test_admin_can_list_documents(client: TestClient, db_session: Session) -> None:
    admin = make_user(db_session, is_admin=True)

    res = client.get("/api/admin/documents", headers=auth_headers(admin))

    assert res.status_code == 200
    assert set(res.json()) == {"documents", "chunk_count"}
