"""POST /api/copilot/turn/stream: Server-Sent Events contract (ADR 0011)."""

import json
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.graphs.state import CopilotState
from app.llm.contracts import ChatTurn, Intent, LLMUnavailable, TextSink
from app.llm.offline import OfflineCopilotModel
from app.models.copilot import CopilotMessage
from tests.factories import auth_headers, make_user

URL = "/api/copilot/turn/stream"


@pytest.fixture
def client(client: TestClient, db_session: Session, monkeypatch: pytest.MonkeyPatch) -> TestClient:
    client.headers.update(auth_headers(make_user(db_session)))
    monkeypatch.setattr("app.api.copilot.check_rate_limit", lambda *args, **kwargs: True)
    return client


def _events(client: TestClient, message: str = "How long can I edit a listing?") -> list[tuple[str, Any]]:
    with client.stream("POST", URL, json={"message": message, "lang": "en"}) as res:
        assert res.status_code == 200
        assert res.headers["content-type"].startswith("text/event-stream")
        body = res.read().decode("utf-8")
    events = []
    for block in body.strip().split("\n\n"):
        fields = dict(line.split(": ", 1) for line in block.split("\n"))
        events.append((fields["event"], json.loads(fields["data"])))
    return events


def test_answer_text_streams_as_deltas_then_done_carries_the_validated_reply(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    async def fake_run(db: Session, state: CopilotState, on_text: TextSink | None = None, **_: Any) -> CopilotState:
        assert on_text is not None
        await on_text("You have 30 days ")
        await on_text("[1] [9].")
        # validate_citations removed the fabricated [9]; the final event must say so.
        return {"intent": Intent.KNOWLEDGE, "assistant_message": "You have 30 days [1]."}

    monkeypatch.setattr("app.services.copilot_turns.run_copilot", fake_run)

    events = _events(client)

    assert [name for name, _ in events] == ["delta", "delta", "done"]
    assert "".join(data["text"] for name, data in events if name == "delta") == "You have 30 days [1] [9]."
    done = events[-1][1]
    assert done["assistant_message"] == "You have 30 days [1]."
    assert done["intent"] == "knowledge_rag" and done["thread_id"]


def test_replies_written_by_code_arrive_in_a_single_done_event(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr("app.graphs.copilot_graph.get_copilot_model", OfflineCopilotModel)

    events = _events(client, "Looking to buy petrol, up to 100k")

    assert [name for name, _ in events] == ["done"]
    assert events[0][1]["filters"]["fuel"] == "petrol"


def test_a_model_outage_becomes_an_error_event_and_nothing_is_stored(
    client: TestClient, db_session: Session, monkeypatch: pytest.MonkeyPatch
) -> None:
    class Unavailable(OfflineCopilotModel):
        async def classify(self, message: str, history: list[ChatTurn], lang: str) -> Intent:
            raise LLMUnavailable("down", retry_after_seconds=20)

    monkeypatch.setattr("app.graphs.copilot_graph.get_copilot_model", Unavailable)
    before = db_session.scalar(select(func.count()).select_from(CopilotMessage))

    events = _events(client)

    assert events == [
        ("error", {"status": 503, "code": "copilot_unavailable", "detail": events[0][1]["detail"], "retry_after": 20})
    ]
    assert db_session.scalar(select(func.count()).select_from(CopilotMessage)) == before


def test_an_unexpected_failure_still_ends_the_stream_with_an_error_event(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    async def broken(*args: Any, **kwargs: Any) -> CopilotState:
        raise RuntimeError("bug")

    monkeypatch.setattr("app.services.copilot_turns.run_copilot", broken)

    assert _events(client) == [
        (
            "error",
            {
                "status": 500,
                "code": "copilot_failed",
                "detail": "The copilot failed unexpectedly.",
                "retry_after": None,
            },
        )
    ]


def test_a_completed_streamed_turn_is_stored_and_continues_the_thread(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr("app.graphs.copilot_graph.get_copilot_model", OfflineCopilotModel)
    first = _events(client, "I want to sell my Seat")[-1][1]

    with client.stream("POST", URL, json={"message": "Leon", "lang": "en", "thread_id": first["thread_id"]}) as res:
        body = res.read().decode("utf-8")
    second = json.loads(body.strip().split("\n\n")[-1].split("data: ", 1)[1])

    assert second["thread_id"] == first["thread_id"]
    assert second["intent"] == "sell_listing"


def test_signed_out_requests_fail_before_the_stream_starts(client: TestClient) -> None:
    del client.headers["Authorization"]

    res = client.post(URL, json={"message": "hi", "lang": "en"})

    assert res.status_code == 401
    assert res.headers["content-type"].startswith("application/json")
