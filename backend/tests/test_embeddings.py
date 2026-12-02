import math

import pytest

from app.rag.embeddings import LOCAL_MODELS, HashEmbeddings, LocalEmbeddings


def test_hash_embeddings_are_finite_deterministic_unit_vectors() -> None:
    provider = HashEmbeddings(dims=64)
    vectors = provider.embed_passages([f"chunk {i}" for i in range(500)])

    for vec in vectors:
        assert len(vec) == 64
        assert all(math.isfinite(x) for x in vec)
        assert math.isclose(math.fsum(x * x for x in vec), 1.0, rel_tol=1e-4)
    assert provider.embed_query("same text") == provider.embed_query("same text")


def test_local_provider_adds_model_specific_prefixes(monkeypatch: pytest.MonkeyPatch) -> None:
    provider = LocalEmbeddings("intfloat/multilingual-e5-large", cache_dir=None)
    seen: list[str] = []

    def fake_embed(texts: list[str]) -> list[list[float]]:
        seen.extend(texts)
        return [[0.0] * provider.dims for _ in texts]

    monkeypatch.setattr(provider, "_embed", fake_embed)

    provider.embed_query("How long?")
    provider.embed_passages(["Section text"])

    assert seen == ["query: How long?", "passage: Section text"]
    assert provider.dims == LOCAL_MODELS["intfloat/multilingual-e5-large"].dims


def test_unknown_local_model_is_rejected() -> None:
    with pytest.raises(ValueError, match="Unsupported local embedding model"):
        LocalEmbeddings("some/unknown-model", cache_dir=None)
