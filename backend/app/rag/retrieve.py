from sqlalchemy import select, text
from sqlalchemy.orm import Session, selectinload

from app.models.document import Document, DocumentChunk
from app.rag.embeddings import embed_query
from app.rag.languages import Language
from app.schemas.copilot import SourceRef


def retrieve_chunks(db: Session, query: str, language: Language, top_k: int = 4) -> list[tuple[DocumentChunk, float]]:
    """Nearest chunks among documents in `language`; each language version is a separate corpus."""
    vector = embed_query(query)
    # Today the planner answers this query from ix_documents_language plus a sort (tiny corpus).
    # Once it picks the HNSW index, the language filter is applied after the approximate search
    # and could return fewer than top_k rows; iterative scans keep searching until enough rows
    # pass, and strict_order keeps exact distance order. SET LOCAL ends with the transaction.
    db.execute(text("SET LOCAL hnsw.iterative_scan = strict_order"))
    distance = DocumentChunk.embedding.cosine_distance(vector)
    stmt = (
        select(DocumentChunk, distance.label("distance"))
        .join(Document, Document.id == DocumentChunk.document_id)
        .options(selectinload(DocumentChunk.document))
        .where(DocumentChunk.embedding.is_not(None), Document.language == language)
        .order_by(distance)
        .limit(top_k)
    )
    rows = db.execute(stmt).all()
    return [(row[0], float(row[1])) for row in rows]


def chunks_to_sources(rows: list[tuple[DocumentChunk, float]]) -> list[SourceRef]:
    sources: list[SourceRef] = []
    for chunk, _dist in rows:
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


def build_context(rows: list[tuple[DocumentChunk, float]]) -> str:
    parts = []
    for i, (chunk, _) in enumerate(rows, start=1):
        title = chunk.document.title if chunk.document else "Document"
        heading = f" — {chunk.heading}" if chunk.heading else ""
        parts.append(f"[{i}] {title}{heading}\n{chunk.content}")
    return "\n\n".join(parts)
