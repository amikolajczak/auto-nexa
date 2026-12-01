import hashlib
import logging
import struct

import httpx
import numpy as np

from app.core.config import get_settings

logger = logging.getLogger(__name__)


def _local_embedding(text: str, dims: int) -> list[float]:
    """Deterministic fallback embedding when no API key is configured (demo / offline eval)."""
    digest = hashlib.sha256(text.encode("utf-8")).digest()
    rng_seed = int.from_bytes(digest[:8], "little") % (2**32 - 1)
    rng = np.random.default_rng(rng_seed)
    vec = rng.standard_normal(dims).astype(np.float32)
    # Mix in more hash bytes for slight differentiation
    for i in range(0, min(len(digest), dims), 4):
        chunk = digest[i : i + 4]
        if len(chunk) == 4:
            vec[i % dims] += struct.unpack("f", chunk)[0] * 0.01
    norm = np.linalg.norm(vec) or 1.0
    return [float(x) for x in vec / norm]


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
