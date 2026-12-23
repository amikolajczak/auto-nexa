"""Copilot turns: JSON (`/turn`) or a Server-Sent Events stream (`/turn/stream`), ADR 0011.

Both run the same `_execute`: open the thread, run the graph, store the completed turn. The
stream additionally forwards the knowledge-base answer as it is written, then sends the full,
validated response as its last event.

The database session is opened by `_execute` itself rather than through `Depends(get_db)`:
FastAPI closes yield-dependencies before a streaming body runs, and the graph needs the
session while it streams. Blocking work (database, Redis, embeddings) runs in worker threads,
so a turn waiting on the model holds no thread.
"""

import asyncio
import json
import time
import uuid
from collections.abc import AsyncIterator, Callable
from contextlib import AbstractContextManager
from dataclasses import dataclass

from fastapi import APIRouter, Depends, status
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.api.errors import ApiError, ErrorCode
from app.core.config import get_settings
from app.core.logging import get_logger
from app.db.session import SessionLocal
from app.graphs.copilot_graph import run_copilot
from app.graphs.i18n_msgs import msg
from app.graphs.state import CopilotState
from app.llm.contracts import Intent, LLMError, LLMOutputError, LLMRefused, LLMUnavailable, TextSink
from app.models.user import User
from app.schemas.copilot import CopilotTurnRequest, CopilotTurnResponse
from app.services.copilot_threads import open_thread, recent_turns, record_turn
from app.services.redis_client import check_rate_limit

router = APIRouter(prefix="/copilot", tags=["copilot"])
logger = get_logger(__name__)

SessionFactory = Callable[[], AbstractContextManager[Session]]


def get_session_factory() -> SessionFactory:
    """Opens the turn's own session; tests override it to share their transactional session."""
    return SessionLocal


@dataclass(frozen=True)
class _Failure:
    status: int
    code: ErrorCode
    detail: str
    retry_after: int | None = None

    def as_http(self) -> ApiError:
        headers = {"Retry-After": str(self.retry_after)} if self.retry_after else None
        return ApiError(self.status, self.code, self.detail, headers=headers)

    def as_event(self) -> dict[str, object]:
        return {"status": self.status, "code": self.code, "detail": self.detail, "retry_after": self.retry_after}


def _failure(exc: LLMError, user_id: int) -> _Failure:
    if isinstance(exc, LLMUnavailable):
        logger.warning("copilot_model_unavailable", reason=str(exc), user=user_id)
        return _Failure(
            status.HTTP_503_SERVICE_UNAVAILABLE,
            ErrorCode.COPILOT_UNAVAILABLE,
            "The copilot is temporarily unavailable. Please try again shortly.",
            exc.retry_after_seconds,
        )
    logger.error("copilot_model_output_invalid", reason=str(exc), user=user_id)
    return _Failure(
        status.HTTP_502_BAD_GATEWAY,
        ErrorCode.COPILOT_BAD_OUTPUT,
        "The copilot returned an unusable answer. Please rephrase.",
    )


def _enforce_rate_limit(user_id: int) -> None:
    key = f"copilot:rl:{user_id}"
    try:
        allowed = check_rate_limit(key, get_settings().copilot_rate_limit_per_minute)
    except Exception:
        # Fail open: a Redis outage should degrade abuse protection, not take the copilot
        # down. It must be visible, though, since the limit is silently off while it lasts.
        logger.warning("rate_limit_unavailable", key=key, exc_info=True)
        allowed = True
    if not allowed:
        raise ApiError(status.HTTP_429_TOO_MANY_REQUESTS, ErrorCode.RATE_LIMITED, "Rate limit exceeded")


async def _execute(
    sessions: SessionFactory, user_id: int, body: CopilotTurnRequest, on_text: TextSink | None = None
) -> CopilotTurnResponse:
    """One turn. Raises LLMUnavailable / LLMOutputError; a refusal is an ordinary reply."""
    started = time.perf_counter()
    lang = body.lang or "pl"
    with sessions() as db:
        thread = await asyncio.to_thread(open_thread, db, body.thread_id, user_id)
        history = await asyncio.to_thread(recent_turns, db, thread)
        state: CopilotState = {"message": body.message, "history": history, "draft": body.draft, "lang": lang}
        result: CopilotState
        try:
            result = await run_copilot(db, state, on_text=on_text)
        except LLMRefused:
            logger.info("copilot_model_refused", user=user_id)
            result = {"intent": Intent.OTHER, "assistant_message": msg(lang, "refused")}
        assistant_message = result.get("assistant_message", "")
        # Only completed turns are stored; a failed one leaves the thread as it was.
        await asyncio.to_thread(record_turn, db, thread, body.message, assistant_message)
        thread_id: uuid.UUID = thread.id

    latency_ms = int((time.perf_counter() - started) * 1000)
    logger.info("copilot_turn", intent=result.get("intent"), latency_ms=latency_ms, user=user_id, turns=len(history))
    return CopilotTurnResponse(
        thread_id=thread_id,
        intent=result.get("intent", Intent.OTHER),
        assistant_message=assistant_message,
        listing_draft=result.get("listing_draft"),
        filters=result.get("filters"),
        missing_fields=result.get("missing_fields", []),
        sources=result.get("sources", []),
        answer_language=result.get("answer_language"),
        latency_ms=latency_ms,
    )


@router.post("/turn", response_model=CopilotTurnResponse)
async def copilot_turn(
    body: CopilotTurnRequest,
    # Signed-in users only, as in the UI: every turn costs model calls and is stored (ADR 0010).
    user: User = Depends(get_current_user),
    sessions: SessionFactory = Depends(get_session_factory),
) -> CopilotTurnResponse:
    await asyncio.to_thread(_enforce_rate_limit, user.id)
    try:
        return await _execute(sessions, user.id, body)
    except (LLMUnavailable, LLMOutputError) as exc:
        raise _failure(exc, user.id).as_http() from exc


def _sse(event: str, data: object) -> str:
    return f"event: {event}\ndata: {json.dumps(data, ensure_ascii=False)}\n\n"


async def _stream_turn(sessions: SessionFactory, user_id: int, body: CopilotTurnRequest) -> AsyncIterator[str]:
    """`delta` events with answer text as it is generated, then `done` (the full response,
    whose `assistant_message` replaces the streamed text) or `error` ({status, detail, retry_after})."""
    pieces: asyncio.Queue[str | None] = asyncio.Queue()

    async def forward(text: str) -> None:
        await pieces.put(text)

    async def run() -> CopilotTurnResponse:
        try:
            return await _execute(sessions, user_id, body, on_text=forward)
        finally:
            await pieces.put(None)

    task = asyncio.create_task(run())
    try:
        while (piece := await pieces.get()) is not None:
            yield _sse("delta", {"text": piece})
        response = await task
    except (LLMUnavailable, LLMOutputError) as exc:
        failure = _failure(exc, user_id)
        yield _sse("error", failure.as_event())
        return
    except Exception:
        # The 200 status is already sent, so a bug must still end the stream with an event the
        # client understands rather than a dropped connection.
        logger.exception("copilot_stream_failed", user=user_id)
        unexpected = _Failure(500, ErrorCode.COPILOT_FAILED, "The copilot failed unexpectedly.")
        yield _sse("error", unexpected.as_event())
        return
    finally:
        # The client went away mid-turn: stop the model call; nothing is stored.
        if not task.done():
            task.cancel()
    yield _sse("done", response.model_dump(mode="json"))


@router.post(
    "/turn/stream",
    response_class=StreamingResponse,
    responses={200: {"content": {"text/event-stream": {}}, "description": "Server-Sent Events: delta, done, error"}},
)
async def copilot_turn_stream(
    body: CopilotTurnRequest,
    user: User = Depends(get_current_user),
    sessions: SessionFactory = Depends(get_session_factory),
) -> StreamingResponse:
    # Authentication and the rate limit are checked before the stream starts, so they still
    # come back as ordinary 401 / 429 responses.
    await asyncio.to_thread(_enforce_rate_limit, user.id)
    return StreamingResponse(
        _stream_turn(sessions, user.id, body),
        media_type="text/event-stream",
        # No caching, and no proxy buffering (nginx honours X-Accel-Buffering), so events
        # reach the browser as they are produced.
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )
