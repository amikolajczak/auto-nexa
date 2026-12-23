import time

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.core.config import get_settings
from app.core.logging import get_logger
from app.db.session import get_db
from app.graphs.copilot_graph import run_copilot
from app.graphs.i18n_msgs import msg
from app.graphs.state import CopilotState
from app.llm.contracts import Intent, LLMOutputError, LLMRefused, LLMUnavailable
from app.models.user import User
from app.schemas.copilot import CopilotTurnRequest, CopilotTurnResponse
from app.services.copilot_threads import open_thread, recent_turns, record_turn
from app.services.redis_client import check_rate_limit

router = APIRouter(prefix="/copilot", tags=["copilot"])
logger = get_logger(__name__)


@router.post("/turn", response_model=CopilotTurnResponse)
def copilot_turn(
    body: CopilotTurnRequest,
    db: Session = Depends(get_db),
    # Signed-in users only, as in the UI: every turn costs model calls and is stored (ADR 0010).
    user: User = Depends(get_current_user),
) -> CopilotTurnResponse:
    settings = get_settings()
    identity = str(user.id)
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
    lang = body.lang or "pl"
    thread = open_thread(db, body.thread_id, user)
    history = recent_turns(db, thread)
    turn: CopilotState = {"message": body.message, "history": history, "draft": body.draft, "lang": lang}
    result: CopilotState
    try:
        result = run_copilot(db, turn)
    except LLMUnavailable as exc:
        logger.warning("copilot_model_unavailable", reason=str(exc), user=identity)
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="The copilot is temporarily unavailable. Please try again shortly.",
            headers={"Retry-After": str(exc.retry_after_seconds)},
        ) from exc
    except LLMOutputError as exc:
        logger.error("copilot_model_output_invalid", reason=str(exc), user=identity)
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY, detail="The copilot returned an unusable answer. Please rephrase."
        ) from exc
    except LLMRefused:
        logger.info("copilot_model_refused", user=identity)
        result = {"intent": Intent.OTHER, "assistant_message": msg(lang, "refused")}
    assistant_message = result.get("assistant_message", "")
    # Only completed turns are stored; a failed one leaves the thread as it was.
    record_turn(db, thread, body.message, assistant_message)
    latency_ms = int((time.perf_counter() - started) * 1000)
    logger.info("copilot_turn", intent=result.get("intent"), latency_ms=latency_ms, user=identity, turns=len(history))

    return CopilotTurnResponse(
        thread_id=thread.id,
        intent=result.get("intent", Intent.OTHER),
        assistant_message=assistant_message,
        listing_draft=result.get("listing_draft"),
        filters=result.get("filters"),
        missing_fields=result.get("missing_fields", []),
        sources=result.get("sources", []),
        answer_language=result.get("answer_language"),
        latency_ms=latency_ms,
    )
