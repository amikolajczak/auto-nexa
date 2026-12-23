"""One copilot turn of a stored conversation: open the thread, run the graph, store the turn.

Shared by the API (`app.api.copilot`) and the conversation eval (`eval.conversations`), so
the eval measures the code path users run, not a copy of it.
"""

import asyncio
import uuid
from dataclasses import dataclass

from sqlalchemy.orm import Session

from app.core.logging import get_logger
from app.graphs.copilot_graph import run_copilot
from app.graphs.i18n_msgs import msg
from app.graphs.state import CopilotState
from app.llm.contracts import CopilotModel, Intent, LLMRefused, TextSink
from app.schemas.copilot import ListingDraft
from app.schemas.listing import ListingFilters
from app.services.copilot_threads import open_thread, recent_turns, record_turn

logger = get_logger(__name__)


@dataclass(frozen=True)
class TurnOutcome:
    thread_id: uuid.UUID
    history_turns: int  # stored messages the graph was given as context
    result: CopilotState


async def run_turn(
    db: Session,
    *,
    user_id: int,
    thread_id: uuid.UUID | None,
    message: str,
    draft: ListingDraft | None,
    lang: str,
    search: ListingFilters | None = None,
    model: CopilotModel | None = None,
    on_text: TextSink | None = None,
) -> TurnOutcome:
    """Raises LLMUnavailable / LLMOutputError; a refusal is an ordinary reply.

    Blocking database work runs in worker threads, so a turn waiting on the model holds none.
    """
    thread = await asyncio.to_thread(open_thread, db, thread_id, user_id)
    history = await asyncio.to_thread(recent_turns, db, thread)
    state: CopilotState = {"message": message, "history": history, "draft": draft, "search": search, "lang": lang}
    result: CopilotState
    try:
        result = await run_copilot(db, state, model=model, on_text=on_text)
    except LLMRefused:
        logger.info("copilot_model_refused", user=user_id)
        result = {"intent": Intent.OTHER, "assistant_message": msg(lang, "refused")}
    # Only completed turns are stored; a failed one leaves the thread as it was.
    await asyncio.to_thread(record_turn, db, thread, message, result.get("assistant_message", ""))
    return TurnOutcome(thread.id, len(history), result)
