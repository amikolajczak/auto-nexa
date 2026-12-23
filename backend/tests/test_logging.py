import io
import json
import logging
from collections.abc import Iterator

import pytest
import structlog
from fastapi.testclient import TestClient

from app.core.logging import get_logger, setup_logging


@pytest.fixture
def json_lines() -> Iterator[io.StringIO]:
    """Capture what the production formatter writes, one JSON document per line."""
    setup_logging("json")
    root = logging.getLogger()
    stream = io.StringIO()
    handler = logging.StreamHandler(stream)
    handler.setFormatter(root.handlers[0].formatter)
    root.addHandler(handler)
    yield stream
    root.removeHandler(handler)


def _records(stream: io.StringIO) -> list[dict]:
    return [json.loads(line) for line in stream.getvalue().splitlines() if line.strip()]


def test_application_events_are_json_with_fields(json_lines: io.StringIO) -> None:
    get_logger("app.test").warning("rate_limit_unavailable", key="copilot:rl:1")

    record = _records(json_lines)[-1]
    assert record["event"] == "rate_limit_unavailable"
    assert record["key"] == "copilot:rl:1"
    assert record["level"] == "warning"
    assert "timestamp" in record


def test_third_party_stdlib_records_are_json_too(json_lines: io.StringIO) -> None:
    logging.getLogger("uvicorn.access").info('127.0.0.1 - "GET /health/live HTTP/1.1" 200')

    record = _records(json_lines)[-1]
    assert record["logger"] == "uvicorn.access"
    assert "GET /health/live" in record["event"]


def test_exceptions_are_structured(json_lines: io.StringIO) -> None:
    try:
        raise ValueError("boom")
    except ValueError:
        get_logger("app.test").exception("copilot_turn_failed")

    record = _records(json_lines)[-1]
    assert record["event"] == "copilot_turn_failed"
    assert record["exception"][0]["exc_type"] == "ValueError"


def test_request_id_is_bound_for_the_whole_request(json_lines: io.StringIO) -> None:
    from app.main import app

    seen: list[str | None] = []

    @app.get("/_test/log")
    def _log() -> dict:
        seen.append(structlog.contextvars.get_contextvars().get("request_id"))
        get_logger("app.test").info("inside_request")
        return {}

    res = TestClient(app).get("/_test/log", headers={"X-Request-ID": "abc123"})
    app.router.routes.pop()

    assert res.headers["X-Request-ID"] == "abc123"
    assert seen == ["abc123"]
    assert any(r.get("request_id") == "abc123" and r["event"] == "inside_request" for r in _records(json_lines))


def test_cli_tools_can_keep_stdout_for_their_output(capsys: pytest.CaptureFixture[str]) -> None:
    import sys

    setup_logging("json", stream=sys.stderr)
    get_logger("eval").info("reindex_file", path="pl/terms.md")

    captured = capsys.readouterr()
    assert captured.out == ""
    assert json.loads(captured.err.strip().splitlines()[-1])["event"] == "reindex_file"
    setup_logging("json")
