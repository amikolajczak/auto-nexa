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


def check_rate_limit(key: str, limit: int, window_seconds: int = 60, client: redis.Redis | None = None) -> bool:
    """Fixed-window limiter. Return True if the request is allowed.

    The TTL is set only when the window starts (EXPIRE NX). Resetting it on every hit would
    turn the window into "N requests without a pause of `window_seconds`", so a client that
    keeps retrying while limited would stay blocked indefinitely. INCR and EXPIRE run in one
    MULTI/EXEC transaction, so a key cannot be left without a TTL.
    """
    r = client or get_redis()
    pipe = r.pipeline(transaction=True)
    pipe.incr(key)
    pipe.expire(key, window_seconds, nx=True)
    count, _ = pipe.execute()
    return int(count) <= limit


def redis_health() -> bool:
    try:
        return get_redis().ping() is True
    except Exception:
        return False
