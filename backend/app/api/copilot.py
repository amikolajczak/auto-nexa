import time

from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy.orm import Session

from app.api.deps import get_optional_user
from app.core.config import get_settings
from app.core.logging import get_logger
from app.db.session import get_db
from app.graphs.copilot_graph import run_copilot
from app.llm.claude_client import user_facing_text
from app.llm.contracts import ChatTurn
from app.models.user import User
from app.schemas.copilot import CopilotTurnRequest, CopilotTurnResponse, ListingDraft, SearchFilters, SourceRef
from app.services.redis_client import check_rate_limit

router = APIRouter(prefix="/copilot", tags=["copilot"])
logger = get_logger(__name__)


def _history(body: CopilotTurnRequest) -> list[ChatTurn]:
    """Earlier turns sent by the client, without the current message it repeats at the end."""
    turns = [ChatTurn("user" if m.role == "user" else "assistant", m.content) for m in body.conversation]
    if turns and turns[-1].role == "user" and turns[-1].content.strip() == body.message.strip():
        turns.pop()
    return turns


@router.post("/turn", response_model=CopilotTurnResponse)
def copilot_turn(
    body: CopilotTurnRequest,
    request: Request,
    db: Session = Depends(get_db),
    user: User | None = Depends(get_optional_user),
) -> CopilotTurnResponse:
    settings = get_settings()
    identity = str(user.id) if user else (request.client.host if request.client else "anon")
    key = f"copilot:rl:{identity}"
    try:
        allowed = check_rate_limit(key, settings.copilot_rate_limit_per_minute)
    except Exception:
        # Fail open: a Redis outage should degrade abuse protection, not take the copilot
        # down. It must be visible, though, since the limit is silently off while it lasts.
        logger.warning("rate_limit_unavailable", key=key, exc_info=True)
        allowed = True
    if not allowed:
        raise HTTPException(status_code=status.HTTP_429_TOO_MANY_REQUESTS, detail="Rate limit exceeded")

    started = time.perf_counter()
    try:
        result = run_copilot(
            db, {"message": body.message, "history": _history(body), "draft": body.draft, "lang": body.lang or "pl"}
        )
    except Exception as exc:
        logger.exception("copilot_turn_failed")
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="Copilot temporarily unavailable. Please try again.",
        ) from exc
    latency_ms = int((time.perf_counter() - started) * 1000)

    draft = result.get("listing_draft")
    if isinstance(draft, dict):
        draft = ListingDraft.model_validate(draft)
    filters = result.get("filters")
    if isinstance(filters, dict):
        filters = SearchFilters.model_validate(filters)
    sources = result.get("sources") or []
    parsed_sources: list[SourceRef] = []
    for s in sources:
        if isinstance(s, SourceRef):
            parsed_sources.append(s)
        else:
            parsed_sources.append(SourceRef.model_validate(s))

    logger.info("copilot_turn", intent=result.get("intent"), latency_ms=latency_ms, user=identity)

    assistant = user_facing_text(result.get("assistant_message")) or str(result.get("assistant_message") or "")
    # Never leak raw router/JSON payloads into the chat bubble
    if assistant.lstrip().startswith("{") and '"intent"' in assistant:
        assistant = user_facing_text(assistant) or "…"

    return CopilotTurnResponse(
        intent=result.get("intent") or "other",
        assistant_message=assistant,
        listing_draft=draft,
        filters=filters,
        missing_fields=list(result.get("missing_fields") or []),
        sources=parsed_sources,
        answer_language=result.get("answer_language"),
        latency_ms=latency_ms,
    )
