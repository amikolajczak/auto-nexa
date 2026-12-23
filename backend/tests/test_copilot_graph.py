import asyncio
from typing import cast

import pytest
from sqlalchemy.orm import Session

from app.graphs import copilot_graph as graph_module
from app.graphs.copilot_graph import copilot_graph, run_copilot


def test_graph_is_compiled_once_per_process() -> None:
    assert copilot_graph() is copilot_graph()


def test_runs_reuse_the_compiled_graph(monkeypatch: pytest.MonkeyPatch) -> None:
    builds = 0
    original = graph_module.build_copilot_graph

    def counting() -> object:
        nonlocal builds
        builds += 1
        return original()

    monkeypatch.setattr(graph_module, "build_copilot_graph", counting)
    graph_module.copilot_graph.cache_clear()
    for message in ("Selling a Seat Altea 2012", "Looking to buy petrol from 2020"):
        asyncio.run(run_copilot(cast(Session, None), {"message": message, "lang": "en", "history": [], "draft": None}))

    assert builds == 1
    graph_module.copilot_graph.cache_clear()
