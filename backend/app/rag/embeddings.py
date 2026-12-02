import hashlib
import logging

import httpx
import numpy as np

from app.core.config import get_settings

logger = logging.getLogger(__name__)


def _local_embedding(text: str, dims: int) -> list[float]:
    """Deterministic fallback embedding when no API key is configured (demo / offline eval)."""
    digest = hashlib.sha256(text.encode("utf-8")).digest()
    rng_seed = int.from_bytes(digest[:8], "little") % (2**32 - 1)
    rng = np.random.default_rng(rng_seed)
    # Reinterpreting raw hash bytes as float32 is NOT safe: some byte patterns are NaN or
    # inf, which pgvector rejects. The seeded RNG alone already makes the vector deterministic.
    vec = rng.standard_normal(dims).astype(np.float32)
    norm = np.linalg.norm(vec) or 1.0
    return [float(x) for x in vec / norm]


def describe_embeddings() -> dict[str, str | int]:
    """Which embedding setup is active; recorded with evaluation results."""
    settings = get_settings()
    if settings.embedding_api_key:
        return {"provider": "api", "model": settings.embedding_model, "dims": settings.embedding_dims}
    return {"provider": "hash-fallback", "model": "sha256-seeded-random", "dims": settings.embedding_dims}


def embed_texts(texts: list[str]) -> list[list[float]]:
    settings = get_settings()
    if not settings.embedding_api_key:
        logger.warning('"embedding_fallback","reason":"missing_api_key"')
        return [_local_embedding(t, settings.embedding_dims) for t in texts]

    headers = {
        "Authorization": f"Bearer {settings.embedding_api_key}",
        "Content-Type": "application/json",
    }
    payload = {"model": settings.embedding_model, "input": texts}
    with httpx.Client(base_url=settings.embedding_base_url, timeout=60.0) as client:
        resp = client.post("/embeddings", headers=headers, json=payload)
        resp.raise_for_status()
        data = resp.json()["data"]
        data_sorted = sorted(data, key=lambda x: x["index"])
        return [row["embedding"] for row in data_sorted]


def embed_query(text: str) -> list[float]:
    return embed_texts([text])[0]
