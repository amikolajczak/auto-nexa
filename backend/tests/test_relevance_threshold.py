import pytest

from app.core.config import get_settings
from app.rag.embeddings import LOCAL_MODELS, relevance_threshold


def test_default_model_has_a_calibrated_threshold() -> None:
    assert LOCAL_MODELS[get_settings().embedding_local_model].max_distance == 0.20


def test_the_light_model_has_its_own_calibrated_threshold() -> None:
    # MiniLM's distances run much higher than e5's: e5's 0.20 would reject almost every answer.
    assert LOCAL_MODELS["sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2"].max_distance == 0.70


def test_uncalibrated_provider_has_no_cut_off() -> None:
    assert relevance_threshold() is None  # tests run on the hash provider


def test_a_padded_model_keeps_its_own_calibration(monkeypatch: pytest.MonkeyPatch) -> None:
    from app.rag import embeddings

    model = "intfloat/multilingual-e5-large"
    padded = embeddings.ZeroPadded(embeddings.LocalEmbeddings(model, cache_dir=None), dims=2048)
    monkeypatch.setattr(embeddings, "get_embedding_provider", lambda: padded)

    assert relevance_threshold() == LOCAL_MODELS[model].max_distance


def test_configured_override_wins(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(get_settings(), "retrieval_max_distance", 0.3)

    assert relevance_threshold() == 0.3
