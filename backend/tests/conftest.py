"""Shared fixtures.

Database tests run against a real PostgreSQL + pgvector instance pointed to by
TEST_DATABASE_URL (see docs/decisions/0002-test-against-real-postgres.md). The schema is
built with Alembic, so migrations are exercised too. Each test runs inside a transaction
that is rolled back afterwards, so tests stay isolated without truncating tables.

Without TEST_DATABASE_URL, database tests are skipped and pure unit tests still run.
"""

import os
import tempfile
from collections.abc import Iterator
from pathlib import Path

# Settings are read once and cached, and the engine is created at import time,
# so the environment must be prepared before anything from `app` is imported.
TEST_DATABASE_URL = os.environ.get("TEST_DATABASE_URL")
if TEST_DATABASE_URL:
    os.environ["DATABASE_URL"] = TEST_DATABASE_URL
os.environ["LOCAL_STORAGE_DIR"] = tempfile.mkdtemp(prefix="autonexa-test-uploads-")
# Deterministic, dependency-free vectors: tests check plumbing, eval/retrieval.py checks quality.
os.environ["EMBEDDING_PROVIDER"] = "hash"
# Never call the real model from tests, whatever the developer's environment holds.
os.environ["ANTHROPIC_API_KEY"] = ""

from contextlib import nullcontext  # noqa: E402

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402
from sqlalchemy import Engine  # noqa: E402
from sqlalchemy.orm import Session  # noqa: E402

BACKEND_DIR = Path(__file__).resolve().parents[1]


@pytest.fixture(scope="session")
def db_engine() -> Iterator[Engine]:
    if not TEST_DATABASE_URL:
        pytest.skip("TEST_DATABASE_URL is not set")

    from alembic import command
    from alembic.config import Config

    from app.db.session import engine

    config = Config(str(BACKEND_DIR / "alembic.ini"))
    config.set_main_option("script_location", str(BACKEND_DIR / "alembic"))
    command.upgrade(config, "head")
    yield engine
    engine.dispose()


@pytest.fixture
def db_session(db_engine: Engine) -> Iterator[Session]:
    """Session bound to an outer transaction that is rolled back after the test.

    `create_savepoint` turns the application's own `commit()` calls into savepoint
    releases, so service code runs unchanged while nothing is persisted.
    """
    connection = db_engine.connect()
    transaction = connection.begin()
    session = Session(bind=connection, join_transaction_mode="create_savepoint")
    try:
        yield session
    finally:
        session.close()
        transaction.rollback()
        connection.close()


@pytest.fixture
def client(db_session: Session) -> Iterator[TestClient]:
    """API client using the per-test session. Lifespan hooks are intentionally not run."""
    from app.api.copilot import get_session_factory
    from app.db.session import get_db
    from app.main import app

    app.dependency_overrides[get_db] = lambda: db_session
    # Copilot turns open their own session (it must outlive the request for streaming);
    # in tests they share the per-test one and must not close it.
    app.dependency_overrides[get_session_factory] = lambda: lambda: nullcontext(db_session)
    try:
        yield TestClient(app)
    finally:
        app.dependency_overrides.clear()
