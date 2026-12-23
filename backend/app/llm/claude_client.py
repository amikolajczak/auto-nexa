"""The shared Anthropic client."""

from functools import cache

from anthropic import Anthropic

from app.core.config import get_settings


@cache
def get_anthropic() -> Anthropic | None:
    """One client per process (connection pooling); None when no key is configured."""
    settings = get_settings()
    if not settings.anthropic_api_key:
        return None
    return Anthropic(
        api_key=settings.anthropic_api_key,
        timeout=settings.anthropic_timeout_seconds,
        max_retries=settings.anthropic_max_retries,
    )
