import math

import pytest

from app.core.config import Settings
from app.rag.embeddings import LOCAL_COLUMN_DIMS, LocalEmbeddings, ZeroPadded, build_embedding_provider

MINILM = "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2"


def _settings(**overrides: object) -> Settings:
    return Settings(_env_file=None, embedding_provider="local", **overrides)  # type: ignore[arg-type]


def _cosine(a: list[float], b: list[float]) -> float:
    dot = math.fsum(x * y for x, y in zip(a, b, strict=True))
    return dot / math.sqrt(math.fsum(x * x for x in a) * math.fsum(y * y for y in b))


class _Fixed:
    """A stand-in for a 3-dimensional model."""

    dims = 3

    def embed_passages(self, texts: list[str]) -> list[list[float]]:
        return [[1.0, 2.0, 2.0], [2.0, -1.0, 0.5]][: len(texts)]

    def embed_query(self, text: str) -> list[float]:
        return [0.5, 0.5, 1.0]

    def describe(self) -> dict[str, object]:
        return {"provider": "fixed", "model": "three", "dims": 3}


def test_padding_fills_the_column_and_keeps_cosine_similarity() -> None:
    inner = _Fixed()
    padded = ZeroPadded(inner, dims=8)

    query = padded.embed_query("q")
    passages = padded.embed_passages(["a", "b"])

    assert padded.dims == 8 and len(query) == 8 and all(len(p) == 8 for p in passages)
    assert query[3:] == [0.0] * 5
    for original, extended in zip(inner.embed_passages(["a", "b"]), passages, strict=True):
        assert math.isclose(_cosine(inner.embed_query("q"), original), _cosine(query, extended))


def test_padding_is_recorded_so_a_model_change_reindexes() -> None:
    description = ZeroPadded(_Fixed(), dims=8).describe()

    assert description == {"provider": "fixed", "model": "three", "dims": 8, "model_dims": 3}


def test_a_smaller_local_model_is_padded_to_the_column() -> None:
    provider = build_embedding_provider(_settings(embedding_local_model=MINILM))

    assert isinstance(provider, ZeroPadded)
    assert isinstance(provider.inner, LocalEmbeddings)
    assert provider.dims == LOCAL_COLUMN_DIMS == 1024


def test_a_local_model_of_the_column_size_is_used_as_is() -> None:
    provider = build_embedding_provider(_settings(embedding_local_model="intfloat/multilingual-e5-large"))

    assert isinstance(provider, LocalEmbeddings)


def test_a_stale_embedding_dims_does_not_resize_a_local_model() -> None:
    # .env files from before ADR 0006 still say 1536; it sizes only the api and hash providers.
    provider = build_embedding_provider(
        _settings(embedding_local_model="intfloat/multilingual-e5-large", embedding_dims=1536)
    )

    assert provider.dims == 1024


def test_a_model_larger_than_the_column_is_refused() -> None:
    with pytest.raises(ValueError, match="vector column"):
        build_embedding_provider(_settings(embedding_local_model=MINILM), column_dims=256)
