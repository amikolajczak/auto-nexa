"""The shared Anthropic client."""

from functools import cache

from anthropic import AsyncAnthropic

from app.core.config import get_settings


@cache
def get_anthropic() -> AsyncAnthropic | None:
    """One async client per process (connection pooling); None when no key is configured.

    The client's connection pool belongs to the event loop that first uses it, which is the
    server's single loop. Scripts that call it run everything inside one `asyncio.run`.
    """
    settings = get_settings()
    if not settings.anthropic_api_key:
        return None
    return AsyncAnthropic(
        api_key=settings.anthropic_api_key,
        timeout=settings.anthropic_timeout_seconds,
        max_retries=settings.anthropic_max_retries,
    )
