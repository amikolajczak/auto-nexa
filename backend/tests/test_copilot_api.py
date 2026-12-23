"""HTTP contract of POST /api/copilot/turn: model failures become explicit statuses."""

from collections.abc import Callable
from decimal import Decimal

import httpx
import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.graphs.i18n_msgs import msg
from app.llm.contracts import ChatTurn, Intent, LLMOutputError, LLMRefused, LLMUnavailable
from app.llm.offline import OfflineCopilotModel
from tests.factories import auth_headers, make_listing, make_user

InstallModel = Callable[[OfflineCopilotModel], None]


class FailingModel(OfflineCopilotModel):
    def __init__(self, error: Exception) -> None:
        self.error = error

    async def classify(self, message: str, history: list[ChatTurn], lang: str) -> Intent:
        raise self.error


@pytest.fixture
def use_model(monkeypatch: pytest.MonkeyPatch) -> InstallModel:
    def install(model: OfflineCopilotModel) -> None:
        monkeypatch.setattr("app.graphs.copilot_graph.get_copilot_model", lambda: model)

    return install


@pytest.fixture
def client(client: TestClient, db_session: Session) -> TestClient:
    """The shared client, signed in: the copilot is for signed-in users only."""
    client.headers.update(auth_headers(make_user(db_session)))
    return client


def _turn(client: TestClient, message: str = "Looking to buy petrol") -> httpx.Response:
    return client.post("/api/copilot/turn", json={"message": message, "lang": "en"})


def test_unavailable_model_is_503_with_retry_after(client: TestClient, use_model: InstallModel) -> None:
    use_model(FailingModel(LLMUnavailable("rate limited", retry_after_seconds=42)))

    res = _turn(client)

    assert res.status_code == 503
    assert res.headers["Retry-After"] == "42"


def test_unusable_output_is_502(client: TestClient, use_model: InstallModel) -> None:
    use_model(FailingModel(LLMOutputError("cut off")))

    assert _turn(client).status_code == 502


def test_refusal_is_a_normal_reply(client: TestClient, use_model: InstallModel) -> None:
    use_model(FailingModel(LLMRefused("no")))

    res = _turn(client)

    assert res.status_code == 200
    assert (res.json()["intent"], res.json()["assistant_message"]) == ("other", msg("en", "refused"))


def test_successful_turn_returns_typed_fields(client: TestClient, use_model: InstallModel) -> None:
    use_model(OfflineCopilotModel())

    body = _turn(client, "Looking to buy petrol, up to 100k, from 2020").json()

    assert body["intent"] == "buy_search"
    assert body["filters"]["fuel"] == "petrol"
    assert body["missing_fields"] == [] and body["sources"] == []


def test_copilot_filters_are_the_listings_search_filters(client: TestClient) -> None:
    # One model for both: the copilot cannot return a filter the listings API does not
    # accept, and the OpenAPI schema says so (enums included).
    # The search sent in and the filters returned are the same model; OpenAPI lists its
    # request and response forms separately (a Decimal is a string on the way out).
    schemas = client.get("/openapi.json").json()["components"]["schemas"]
    returned = schemas["CopilotTurnResponse"]["properties"]["filters"]
    sent = schemas["CopilotTurnRequest"]["properties"]["search"]

    assert {"$ref": "#/components/schemas/ListingFilters-Output"} in returned["anyOf"]
    assert {"$ref": "#/components/schemas/ListingFilters-Input"} in sent["anyOf"]
    assert "SearchFilters" not in schemas


def test_copilot_filters_search_listings_as_returned(
    client: TestClient, use_model: InstallModel, db_session: Session
) -> None:
    owner = make_user(db_session)
    wanted = make_listing(db_session, owner, fuel="petrol", year=2021, price=Decimal("90000"))
    make_listing(db_session, owner, fuel="diesel", year=2021, price=Decimal("90000"))
    make_listing(db_session, owner, fuel="petrol", year=2018, price=Decimal("90000"))
    use_model(OfflineCopilotModel())

    filters = _turn(client, "Looking to buy petrol, up to 100k, from 2020").json()["filters"]
    params = {key: value for key, value in filters.items() if value is not None}
    found = client.get("/api/listings", params=params).json()

    assert [item["id"] for item in found["items"]] == [wanted.id]


def test_a_buy_turn_refines_the_search_the_client_sends(client: TestClient, use_model: InstallModel) -> None:
    use_model(OfflineCopilotModel())

    res = client.post(
        "/api/copilot/turn",
        json={"message": "Looking to buy petrol", "lang": "en", "search": {"body_type": "kombi", "price_max": 60000}},
    )

    filters = {key: value for key, value in res.json()["filters"].items() if value is not None}
    assert filters == {"body_type": "kombi", "price_max": "60000", "fuel": "petrol"}
