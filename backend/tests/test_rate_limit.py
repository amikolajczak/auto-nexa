"""Rate limiter against a real Redis (TEST_REDIS_URL), skipped when it is not configured."""

import os
import time
import uuid
from collections.abc import Iterator

import pytest
import redis

from app.services.redis_client import check_rate_limit

TEST_REDIS_URL = os.environ.get("TEST_REDIS_URL")


@pytest.fixture
def redis_client() -> Iterator[redis.Redis]:
    if not TEST_REDIS_URL:
        pytest.skip("TEST_REDIS_URL is not set")
    client = redis.Redis.from_url(TEST_REDIS_URL, decode_responses=True)
    yield client
    client.close()


@pytest.fixture
def key(redis_client: redis.Redis) -> Iterator[str]:
    name = f"test:rl:{uuid.uuid4().hex}"
    yield name
    redis_client.delete(name)


def test_allows_up_to_limit_then_blocks(redis_client: redis.Redis, key: str) -> None:
    results = [check_rate_limit(key, limit=3, window_seconds=60, client=redis_client) for _ in range(4)]

    assert results == [True, True, True, False]


def test_window_is_not_extended_by_requests_made_while_limited(redis_client: redis.Redis, key: str) -> None:
    def hit() -> bool:
        return check_rate_limit(key, limit=2, window_seconds=2, client=redis_client)

    assert [hit(), hit(), hit()] == [True, True, False]
    time.sleep(1.0)
    assert hit() is False  # still inside the first window; must not push its end back
    time.sleep(1.2)
    assert hit() is True  # first window ended ~2s after it started
