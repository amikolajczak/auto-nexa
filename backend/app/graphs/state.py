from typing import Any, TypedDict

from app.schemas.copilot import ConversationMessage, ListingDraft, SearchFilters, SourceRef


class CopilotState(TypedDict, total=False):
    message: str
    conversation: list[ConversationMessage]
    draft: ListingDraft | None
    mode_hint: str | None
    lang: str
    intent: str
    assistant_message: str
    listing_draft: ListingDraft | None
    filters: SearchFilters | None
    missing_fields: list[str]
    sources: list[SourceRef]
    rag_context: str
    raw: dict[str, Any]
