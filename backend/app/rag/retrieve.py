from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.models.document import DocumentChunk
from app.rag.embeddings import embed_query
from app.schemas.copilot import SourceRef


def retrieve_chunks(db: Session, query: str, top_k: int = 4) -> list[tuple[DocumentChunk, float]]:
    vector = embed_query(query)
    distance = DocumentChunk.embedding.cosine_distance(vector)
    stmt = (
        select(DocumentChunk, distance.label("distance"))
        .options(selectinload(DocumentChunk.document))
        .where(DocumentChunk.embedding.is_not(None))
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
