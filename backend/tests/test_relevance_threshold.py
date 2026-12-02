import pytest

from app.core.config import get_settings
from app.rag.embeddings import LOCAL_MODELS, relevance_threshold


def test_default_model_has_a_calibrated_threshold() -> None:
    assert LOCAL_MODELS[get_settings().embedding_local_model].max_distance == 0.20


def test_uncalibrated_provider_has_no_cut_off() -> None:
    assert relevance_threshold() is None  # tests run on the hash provider


def test_configured_override_wins(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(get_settings(), "retrieval_max_distance", 0.3)

    assert relevance_threshold() == 0.3
