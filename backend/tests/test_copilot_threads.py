"""Server-side copilot conversations: continuity, ownership and retention (ADR 0010)."""

import uuid
from datetime import timedelta
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import func, select, update
from sqlalchemy.orm import Session

from app.llm.contracts import ChatTurn, Intent, LLMUnavailable
from app.llm.offline import OfflineCopilotModel
from app.models.copilot import CopilotMessage, CopilotThread
from app.services.copilot_threads import purge_idle_threads
from tests.factories import auth_headers, make_user

Headers = dict[str, str]


class RecordingModel(OfflineCopilotModel):
    """Offline model that remembers the history each turn was classified with."""

    def __init__(self) -> None:
        self.histories: list[list[ChatTurn]] = []

    async def classify(self, message: str, history: list[ChatTurn], lang: str) -> Intent:
        self.histories.append(list(history))
        return await super().classify(message, history, lang)


@pytest.fixture(autouse=True)
def no_rate_limit(monkeypatch: pytest.MonkeyPatch) -> None:
    # These tests make many turns from one user; the limit itself is covered in test_rate_limit.
    monkeypatch.setattr("app.api.copilot.check_rate_limit", lambda *args, **kwargs: True)


@pytest.fixture
def model(monkeypatch: pytest.MonkeyPatch) -> RecordingModel:
    recording = RecordingModel()
    monkeypatch.setattr("app.graphs.copilot_graph.get_copilot_model", lambda: recording)
    return recording


@pytest.fixture
def alice(db_session: Session) -> Headers:
    return auth_headers(make_user(db_session, email="alice@example.com"))


def _turn(client: TestClient, headers: Headers, message: str, thread_id: Any = None) -> Any:
    payload: dict[str, Any] = {"message": message, "lang": "en"}
    if thread_id is not None:
        payload["thread_id"] = str(thread_id)
    res = client.post("/api/copilot/turn", json=payload, headers=headers)
    assert res.status_code == 200, res.text
    return res.json()


def test_signed_out_turns_are_rejected(client: TestClient, model: RecordingModel) -> None:
    res = client.post("/api/copilot/turn", json={"message": "Looking to buy petrol", "lang": "en"})

    assert res.status_code == 401
    assert model.histories == []


def test_the_server_supplies_earlier_turns_of_the_thread(
    client: TestClient, alice: Headers, model: RecordingModel
) -> None:
    first = _turn(client, alice, "I want to sell my Seat")
    second = _turn(client, alice, "Leon", thread_id=first["thread_id"])

    assert second["thread_id"] == first["thread_id"]
    assert model.histories[0] == []
    assert model.histories[1] == [
        ChatTurn("user", "I want to sell my Seat"),
        ChatTurn("assistant", first["assistant_message"]),
    ]
    # The short follow-up is understood in the context the server kept.
    assert second["intent"] == "sell_listing"


def test_a_new_thread_is_started_without_an_id(client: TestClient, alice: Headers, model: RecordingModel) -> None:
    first = _turn(client, alice, "Looking to buy petrol")
    second = _turn(client, alice, "Looking to buy diesel")

    assert first["thread_id"] != second["thread_id"]
    assert model.histories[1] == []


def test_an_unknown_thread_id_starts_a_new_thread(client: TestClient, alice: Headers, model: RecordingModel) -> None:
    unknown = uuid.uuid4()

    body = _turn(client, alice, "Looking to buy petrol", thread_id=unknown)

    assert body["thread_id"] != str(unknown)


def test_another_users_thread_is_not_continued(
    client: TestClient, db_session: Session, alice: Headers, model: RecordingModel
) -> None:
    bob = auth_headers(make_user(db_session, email="bob@example.com"))
    alices = _turn(client, alice, "I want to sell my Seat")

    bobs = _turn(client, bob, "Leon", thread_id=alices["thread_id"])

    assert bobs["thread_id"] != alices["thread_id"]
    assert model.histories[1] == []
    # Alice's thread is untouched by Bob's attempt.
    stored = db_session.scalars(
        select(CopilotMessage.content).where(CopilotMessage.thread_id == uuid.UUID(alices["thread_id"]))
    ).all()
    assert "Leon" not in stored


def test_failed_turns_are_not_stored(
    client: TestClient, db_session: Session, alice: Headers, monkeypatch: pytest.MonkeyPatch
) -> None:
    class Unavailable(OfflineCopilotModel):
        async def classify(self, message: str, history: list[ChatTurn], lang: str) -> Intent:
            raise LLMUnavailable("down")

    monkeypatch.setattr("app.graphs.copilot_graph.get_copilot_model", Unavailable)
    before = db_session.scalar(select(func.count()).select_from(CopilotMessage))

    res = client.post("/api/copilot/turn", json={"message": "hello", "lang": "en"}, headers=alice)

    assert res.status_code == 503
    assert db_session.scalar(select(func.count()).select_from(CopilotMessage)) == before


def test_only_the_most_recent_turns_are_sent_as_context(
    client: TestClient, alice: Headers, model: RecordingModel
) -> None:
    thread_id = None
    for n in range(6):
        thread_id = _turn(client, alice, f"Looking to buy petrol from {2010 + n}", thread_id=thread_id)["thread_id"]

    assert len(model.histories[-1]) == 8
    assert model.histories[-1][0] == ChatTurn("user", "Looking to buy petrol from 2011")


def test_idle_threads_are_purged_with_their_messages(
    client: TestClient, db_session: Session, alice: Headers, model: RecordingModel
) -> None:
    old = uuid.UUID(_turn(client, alice, "Looking to buy petrol")["thread_id"])
    fresh = uuid.UUID(_turn(client, alice, "Looking to buy diesel")["thread_id"])
    db_session.execute(
        update(CopilotThread).where(CopilotThread.id == old).values(updated_at=func.now() - timedelta(days=40))
    )

    assert purge_idle_threads(db_session, timedelta(days=30)) >= 1
    db_session.expire_all()
    assert db_session.get(CopilotThread, old) is None
    assert db_session.get(CopilotThread, fresh) is not None
    assert db_session.scalars(select(CopilotMessage).where(CopilotMessage.thread_id == old)).all() == []
