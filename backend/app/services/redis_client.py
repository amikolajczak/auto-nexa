from functools import lru_cache

import redis

from app.core.config import get_settings


@lru_cache
def get_redis() -> redis.Redis:
    # Short timeouts: rate limiting and readiness checks must fail fast, not hang a worker.
    return redis.Redis.from_url(
        get_settings().redis_url,
        decode_responses=True,
        socket_connect_timeout=2,
        socket_timeout=2,
    )


def check_rate_limit(key: str, limit: int, window_seconds: int = 60) -> bool:
    """Return True if allowed, False if rate-limited."""
    r = get_redis()
    pipe = r.pipeline()
    pipe.incr(key)
    pipe.expire(key, window_seconds)
    count, _ = pipe.execute()
    return int(count) <= limit


def redis_health() -> bool:
    try:
        return get_redis().ping() is True
    except Exception:
        return False
