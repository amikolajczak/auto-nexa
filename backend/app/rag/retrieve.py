from sqlalchemy import Text, cast, func, literal, select, text
from sqlalchemy.dialects.postgresql import REGCONFIG, TSQUERY
from sqlalchemy.orm import Session, selectinload

from app.models.document import DocumentChunk
from app.rag.embeddings import embed_query
from app.rag.languages import Language
from app.schemas.copilot import SourceRef

# Must match the generated search_vector column (migration 010).
_TEXT_SEARCH_CONFIG: dict[Language, str] = {"en": "english", "pl": "simple"}

ScoredChunk = tuple[DocumentChunk, float]


def retrieve_chunks(db: Session, query: str, language: Language, top_k: int = 4) -> list[ScoredChunk]:
    """Chunks for answering `query` from the `language` corpus."""
    return vector_search(db, query, language, top_k)


def vector_search(db: Session, query: str, language: Language, top_k: int) -> list[ScoredChunk]:
    """Nearest chunks by cosine distance (lower is closer)."""
    vector = embed_query(query)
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


def chunks_to_sources(rows: list[ScoredChunk]) -> list[SourceRef]:
    sources: list[SourceRef] = []
    for chunk, _score in rows:
        excerpt = chunk.content[:280] + ("…" if len(chunk.content) > 280 else "")
        sources.append(
            SourceRef(
                document_id=chunk.document_id,
                title=chunk.document.title if chunk.document else "Document",
                heading=chunk.heading,
                excerpt=excerpt,
            )
        )
    return sources


def build_context(rows: list[ScoredChunk]) -> str:
    parts = []
    for i, (chunk, _) in enumerate(rows, start=1):
        title = chunk.document.title if chunk.document else "Document"
        heading = f" — {chunk.heading}" if chunk.heading else ""
        parts.append(f"[{i}] {title}{heading}\n{chunk.content}")
    return "\n\n".join(parts)
