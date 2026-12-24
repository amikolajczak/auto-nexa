"""Embedding providers behind one interface (selected with EMBEDDING_PROVIDER).

- hash:  deterministic pseudo-random vectors. No dependencies and no meaning; for tests only.
- local: a multilingual model run on CPU through fastembed (ONNX, no PyTorch). Works offline.
- api:   an OpenAI-compatible /embeddings endpoint (EMBEDDING_BASE_URL, EMBEDDING_API_KEY).

Local models are stored in the 1024-dimensional column of migration 008; one with fewer
dimensions is zero-padded to it (`ZeroPadded`), so the database column, the ORM type and the vectors
themselves cannot disagree (see `embedding_dims`).
"""

from __future__ import annotations

import hashlib
import threading
from dataclasses import dataclass
from functools import cache
from typing import Any, Protocol

import httpx
import numpy as np

from app.core.config import Settings, get_settings
from app.core.logging import get_logger

logger = get_logger(__name__)


@dataclass(frozen=True)
class LocalModel:
    dims: int
    # e5 models are trained with these markers and lose quality without them.
    query_prefix: str = ""
    passage_prefix: str = ""
    # Cosine distance above which the best match is treated as "not in the knowledge base".
    # Distances are model-specific, so the value is calibrated per model with
    # `python -m eval.retrieval` (threshold_sweep); None means not calibrated, no cut-off.
    max_distance: float | None = None


LOCAL_MODELS: dict[str, LocalModel] = {
    # 0.70 keeps 37/40 answerable questions and rejects 5/6 off-topic ones (ADR 0015).
    "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2": LocalModel(dims=384, max_distance=0.70),
    "sentence-transformers/paraphrase-multilingual-mpnet-base-v2": LocalModel(dims=768),
    "intfloat/multilingual-e5-large": LocalModel(
        dims=1024, query_prefix="query: ", passage_prefix="passage: ", max_distance=0.20
    ),
}


# document_chunks.embedding as created by migration 008. Local models are padded to it, never
# to EMBEDDING_DIMS: that setting sizes only the api and hash providers, and older .env files
# still carry the pre-0006 value 1536.
LOCAL_COLUMN_DIMS = 1024


class EmbeddingProvider(Protocol):
    dims: int

    def embed_passages(self, texts: list[str]) -> list[list[float]]: ...

    def embed_query(self, text: str) -> list[float]: ...

    def describe(self) -> dict[str, Any]: ...


class HashEmbeddings:
    """Same text, same unit vector; unrelated texts are unrelated. Retrieval quality is chance level."""

    def __init__(self, dims: int) -> None:
        self.dims = dims

    def _vector(self, text: str) -> list[float]:
        digest = hashlib.sha256(text.encode("utf-8")).digest()
        rng = np.random.default_rng(int.from_bytes(digest[:8], "little"))
        vec = rng.standard_normal(self.dims).astype(np.float32)
        return [float(x) for x in vec / (np.linalg.norm(vec) or 1.0)]

    def embed_passages(self, texts: list[str]) -> list[list[float]]:
        return [self._vector(text) for text in texts]

    def embed_query(self, text: str) -> list[float]:
        return self._vector(text)

    def describe(self) -> dict[str, Any]:
        return {"provider": "hash", "model": "sha256-seeded-random", "dims": self.dims}


class LocalEmbeddings:
    def __init__(self, model_name: str, cache_dir: str | None) -> None:
        if model_name not in LOCAL_MODELS:
            raise ValueError(f"Unsupported local embedding model {model_name!r}; choose one of {sorted(LOCAL_MODELS)}")
        self.model_name = model_name
        self.spec = LOCAL_MODELS[model_name]
        self.dims = self.spec.dims
        self._cache_dir = cache_dir
        self._loaded: Any = None
        self._lock = threading.Lock()

    def _model(self) -> Any:
        # Loaded on first use, once per process: request threads may race on the first query.
        with self._lock:
            if self._loaded is None:
                # Imported lazily: onnxruntime is heavy and the hash provider (tests) never needs it.
                from fastembed import TextEmbedding

                logger.info("embedding_model_load", model=self.model_name)
                self._loaded = TextEmbedding(model_name=self.model_name, cache_dir=self._cache_dir)
            return self._loaded

    def _embed(self, texts: list[str]) -> list[list[float]]:
        return [vector.tolist() for vector in self._model().embed(texts)]

    def embed_passages(self, texts: list[str]) -> list[list[float]]:
        return self._embed([self.spec.passage_prefix + text for text in texts])

    def embed_query(self, text: str) -> list[float]:
        return self._embed([self.spec.query_prefix + text])[0]

    def describe(self) -> dict[str, Any]:
        return {"provider": "local", "model": self.model_name, "dims": self.dims}


class ApiEmbeddings:
    def __init__(self, base_url: str, api_key: str, model: str, dims: int) -> None:
        if not api_key:
            raise ValueError("EMBEDDING_PROVIDER=api requires EMBEDDING_API_KEY")
        self.dims = dims
        self._base_url, self._api_key, self._model = base_url, api_key, model

    def embed_passages(self, texts: list[str]) -> list[list[float]]:
        with httpx.Client(base_url=self._base_url, timeout=60.0) as client:
            resp = client.post(
                "/embeddings",
                headers={"Authorization": f"Bearer {self._api_key}"},
                json={"model": self._model, "input": texts},
            )
            resp.raise_for_status()
            rows = sorted(resp.json()["data"], key=lambda row: row["index"])
            return [row["embedding"] for row in rows]

    def embed_query(self, text: str) -> list[float]:
        return self.embed_passages([text])[0]

    def describe(self) -> dict[str, Any]:
        return {"provider": "api", "model": self._model, "dims": self.dims}


class ZeroPadded:
    """A smaller model's vectors, extended with zeros to the column dimension.

    Zeros add nothing to dot products or norms, so cosine distances, rankings and calibrated
    thresholds are exactly those of the model itself. One schema then serves every model, and
    a deployment with little memory can run a lighter one without a migration (ADR 0015).
    """

    def __init__(self, inner: EmbeddingProvider, dims: int) -> None:
        self.inner = inner
        self.dims = dims
        self._padding = [0.0] * (dims - inner.dims)

    def embed_passages(self, texts: list[str]) -> list[list[float]]:
        return [vector + self._padding for vector in self.inner.embed_passages(texts)]

    def embed_query(self, text: str) -> list[float]:
        return self.inner.embed_query(text) + self._padding

    def describe(self) -> dict[str, Any]:
        # Part of the ingest fingerprint: switching models re-embeds the knowledge base.
        return {**self.inner.describe(), "dims": self.dims, "model_dims": self.inner.dims}


def build_embedding_provider(settings: Settings, column_dims: int = LOCAL_COLUMN_DIMS) -> EmbeddingProvider:
    if settings.embedding_provider == "local":
        local = LocalEmbeddings(settings.embedding_local_model, settings.embedding_cache_dir or None)
        if local.dims > column_dims:
            raise ValueError(
                f"{local.model_name} produces {local.dims} dimensions, more than the vector column "
                f"({column_dims}); resize the column with a migration"
            )
        return local if local.dims == column_dims else ZeroPadded(local, column_dims)
    if settings.embedding_provider == "api":
        return ApiEmbeddings(
            settings.embedding_base_url, settings.embedding_api_key, settings.embedding_model, settings.embedding_dims
        )
    return HashEmbeddings(settings.embedding_dims)


@cache
def get_embedding_provider() -> EmbeddingProvider:
    return build_embedding_provider(get_settings())


def embedding_dims() -> int:
    """Dimension of the active provider; used for the pgvector column type."""
    return get_embedding_provider().dims


def relevance_threshold() -> float | None:
    """Max cosine distance for a chunk to count as relevant: configured override, else the model's calibration."""
    settings = get_settings()
    if settings.retrieval_max_distance is not None:
        return settings.retrieval_max_distance
    provider = get_embedding_provider()
    if isinstance(provider, ZeroPadded):
        provider = provider.inner
    return provider.spec.max_distance if isinstance(provider, LocalEmbeddings) else None


def describe_embeddings() -> dict[str, Any]:
    """Which embedding setup is active; recorded with evaluation results."""
    return get_embedding_provider().describe()


def embed_texts(texts: list[str]) -> list[list[float]]:
    return get_embedding_provider().embed_passages(texts)


def embed_query(text: str) -> list[float]:
    return get_embedding_provider().embed_query(text)
