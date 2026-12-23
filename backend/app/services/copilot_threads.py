"""Server-side copilot conversations (ADR 0010).

A thread belongs to the user who started it. A thread id that is unknown or belongs to someone
else is not an error: the turn starts a new thread and returns its id, so a stale id in a
browser (another account signed in, a purged thread) never leaks a conversation or blocks
the copilot.
"""

import uuid
from datetime import timedelta

from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session

from app.core.logging import get_logger
from app.llm.contracts import ChatTurn
from app.models.copilot import CopilotMessage, CopilotThread
from app.models.user import User

logger = get_logger(__name__)

# Turns given to the model as context; older ones stay stored but are not sent.
HISTORY_TURNS = 8


def open_thread(db: Session, thread_id: uuid.UUID | None, user: User) -> CopilotThread:
    """The user's thread `thread_id`, or a new thread if it cannot be continued."""
    if thread_id is not None:
        thread = db.get(CopilotThread, thread_id)
        if thread is not None and thread.user_id == user.id:
            return thread
        logger.info("copilot_thread_not_continued", thread_id=str(thread_id), found=thread is not None)
    thread = CopilotThread(user_id=user.id)
    db.add(thread)
    db.flush()
    return thread


def recent_turns(db: Session, thread: CopilotThread, limit: int = HISTORY_TURNS) -> list[ChatTurn]:
    """The last `limit` messages of the thread, oldest first."""
    rows = db.scalars(
        select(CopilotMessage)
        .where(CopilotMessage.thread_id == thread.id)
        .order_by(CopilotMessage.id.desc())
        .limit(limit)
    ).all()
    return [ChatTurn("user" if row.role == "user" else "assistant", row.content) for row in reversed(rows)]


def record_turn(db: Session, thread: CopilotThread, user_message: str, assistant_message: str) -> None:
    db.add_all(
        [
            CopilotMessage(thread_id=thread.id, role="user", content=user_message),
            CopilotMessage(thread_id=thread.id, role="assistant", content=assistant_message),
        ]
    )
    thread.updated_at = func.now()
    db.commit()


def purge_idle_threads(db: Session, idle_for: timedelta) -> int:
    """Delete threads (and their messages) not used for `idle_for`. Returns how many."""
    result = db.execute(delete(CopilotThread).where(CopilotThread.updated_at < func.now() - idle_for))
    db.commit()
    return int(getattr(result, "rowcount", 0) or 0)
