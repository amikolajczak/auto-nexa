from dataclasses import dataclass
from typing import Literal

import numpy as np
from sqlalchemy import Text, cast, func, literal, select, text
from sqlalchemy.dialects.postgresql import REGCONFIG, TSQUERY
from sqlalchemy.orm import Session, selectinload

from app.core.config import get_settings
from app.models.document import DocumentChunk
from app.rag.embeddings import embed_query
from app.rag.languages import Language
from app.schemas.copilot import SourceRef

# Must match the generated search_vector column (migration 010).
_TEXT_SEARCH_CONFIG: dict[Language, str] = {"en": "english", "pl": "simple"}

# Reciprocal Rank Fusion constant from Cormack et al. (2009); it damps the weight of the very
# top ranks so that agreement between the two lists matters more than either list's #1.
RRF_K = 60
# Each list contributes this many candidates to the fusion.
FUSION_CANDIDATES = 20

SearchMode = Literal["hybrid", "vector", "fulltext"]
ScoredChunk = tuple[DocumentChunk, float]


@dataclass(frozen=True)
class RetrievedChunk:
    chunk: DocumentChunk
    score: float  # ranking score of the chosen mode (higher is better)
    distance: float  # cosine distance between query and chunk, whatever found it (for thresholds)


def retrieve_chunks(
    db: Session, query: str, language: Language, top_k: int = 4, mode: SearchMode | None = None
) -> list[RetrievedChunk]:
    """Chunks for answering `query` from the `language` corpus, best first.

    `mode` defaults to RETRIEVAL_MODE (vector; see ADR 0007 for why hybrid is not the default).
    """
    mode = mode or get_settings().retrieval_mode
    vector = embed_query(query)
    if mode == "vector":
        return [RetrievedChunk(c, 1 - d, d) for c, d in vector_search(db, vector, language, top_k)]
    if mode == "fulltext":
        return [
            RetrievedChunk(c, r, _cosine_distance(vector, c)) for c, r in fulltext_search(db, query, language, top_k)
        ]
    return _reciprocal_rank_fusion(
        vector,
        [
            [chunk for chunk, _ in vector_search(db, vector, language, FUSION_CANDIDATES)],
            [chunk for chunk, _ in fulltext_search(db, query, language, FUSION_CANDIDATES)],
        ],
        top_k,
    )


def _reciprocal_rank_fusion(
    query_vector: list[float], rankings: list[list[DocumentChunk]], top_k: int
) -> list[RetrievedChunk]:
    """Sum 1 / (RRF_K + rank) over the rankings a chunk appears in.

    Fusing ranks rather than raw scores avoids calibrating cosine distance against ts_rank,
    which live on unrelated scales.
    """
    scores: dict[int, float] = {}
    chunks: dict[int, DocumentChunk] = {}
    for ranking in rankings:
        for rank, chunk in enumerate(ranking, start=1):
            scores[chunk.id] = scores.get(chunk.id, 0.0) + 1.0 / (RRF_K + rank)
            chunks[chunk.id] = chunk
    best = sorted(scores, key=lambda chunk_id: (-scores[chunk_id], chunk_id))[:top_k]
    return [RetrievedChunk(chunks[i], scores[i], _cosine_distance(query_vector, chunks[i])) for i in best]


def _cosine_distance(query_vector: list[float], chunk: DocumentChunk) -> float:
    a, b = np.asarray(query_vector, dtype=np.float64), np.asarray(chunk.embedding, dtype=np.float64)
    return float(1.0 - a @ b / ((np.linalg.norm(a) * np.linalg.norm(b)) or 1.0))


def vector_search(db: Session, query_vector: list[float], language: Language, top_k: int) -> list[ScoredChunk]:
    """Nearest chunks by cosine distance (lower is closer)."""
    vector = query_vector
    # The planner currently serves the language filter from an index plus a sort (tiny corpus).
    # Once it picks the HNSW index, the filter is applied after the approximate search and could
    # return fewer than top_k rows; iterative scans keep searching until enough rows pass, and
    # strict_order keeps exact distance order. SET LOCAL ends with the transaction.
    db.execute(text("SET LOCAL hnsw.iterative_scan = strict_order"))
    distance = DocumentChunk.embedding.cosine_distance(vector)
    stmt = (
        select(DocumentChunk, distance.label("distance"))
        .options(selectinload(DocumentChunk.document))
        .where(DocumentChunk.embedding.is_not(None), DocumentChunk.language == language)
        .order_by(distance)
        .limit(top_k)
    )
    return [(chunk, float(score)) for chunk, score in db.execute(stmt).all()]


def fulltext_search(db: Session, query: str, language: Language, top_k: int) -> list[ScoredChunk]:
    """Chunks sharing terms with the query, by ts_rank_cd (higher is better).

    Terms are OR-ed: a natural question ("How long do I have to edit a listing?") rarely has
    every word in one chunk, so AND semantics (plainto_tsquery) would match almost nothing.
    """
    config = cast(_TEXT_SEARCH_CONFIG[language], REGCONFIG)
    normalized = func.immutable_unaccent(query) if language == "pl" else literal(query)
    any_term = cast(func.replace(cast(func.plainto_tsquery(config, normalized), Text), "&", "|"), TSQUERY)
    rank = func.ts_rank_cd(DocumentChunk.search_vector, any_term)
    stmt = (
        select(DocumentChunk, rank.label("rank"))
        .options(selectinload(DocumentChunk.document))
        .where(DocumentChunk.language == language, DocumentChunk.search_vector.op("@@")(any_term))
        .order_by(rank.desc(), DocumentChunk.id)
        .limit(top_k)
    )
    return [(chunk, float(score)) for chunk, score in db.execute(stmt).all()]


def chunks_to_sources(rows: list[RetrievedChunk]) -> list[SourceRef]:
    sources: list[SourceRef] = []
    for ref, chunk in enumerate((row.chunk for row in rows), start=1):
        excerpt = chunk.content[:280] + ("…" if len(chunk.content) > 280 else "")
        sources.append(
            SourceRef(
                ref=ref,
                document_id=chunk.document_id,
                title=chunk.document.title if chunk.document else "Document",
                heading=chunk.heading,
                excerpt=excerpt,
            )
        )
    return sources


def build_context(rows: list[RetrievedChunk]) -> str:
    parts = []
    for i, chunk in enumerate((row.chunk for row in rows), start=1):
        title = chunk.document.title if chunk.document else "Document"
        heading = f" — {chunk.heading}" if chunk.heading else ""
        parts.append(f"[{i}] {title}{heading}\n{chunk.content}")
    return "\n\n".join(parts)
