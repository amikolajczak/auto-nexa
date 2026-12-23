from typing import TypedDict

from app.llm.contracts import ChatTurn, Intent
from app.schemas.copilot import ListingDraft, SourceRef
from app.schemas.listing import ListingFilters


class CopilotState(TypedDict, total=False):
    """One copilot turn. Inputs first; every other key is produced by a node with a typed value."""

    # inputs
    message: str
    history: list[ChatTurn]  # earlier turns of this conversation, oldest first
    draft: ListingDraft | None  # the sell form as the user currently has it
    search: ListingFilters | None  # the search filters as the user currently has them
    lang: str  # UI language
    # language detection
    query_language: str | None  # detected language of the message, if confident
    unsupported_language: str | None  # set when the message is confidently in another language
    answer_language: str | None  # language the knowledge-base answer was produced in
    # results
    intent: Intent
    assistant_message: str
    listing_draft: ListingDraft | None
    filters: ListingFilters | None
    missing_fields: list[str]
    sources: list[SourceRef]
    rag_context: str
