import logging
from pathlib import Path

from sqlalchemy import delete
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.models.document import Document, DocumentChunk
from app.rag.chunking import chunk_markdown, embedding_text
from app.rag.embeddings import embed_texts
from app.rag.languages import KNOWLEDGE_LANGUAGES

logger = logging.getLogger(__name__)


def document_title(text: str, fallback: str) -> str:
    """The document's first-level heading, so titles shown as sources are in the document's language."""
    for line in text.splitlines():
        if line.startswith("# "):
            return line[2:].strip()
    return fallback


def reindex_knowledge(db: Session, knowledge_dir: str | None = None) -> dict:
    settings = get_settings()
    root = Path(knowledge_dir or settings.knowledge_dir)
    if not root.exists():
        raise FileNotFoundError(f"Knowledge dir not found: {root}")

    files = [(lang, path) for lang in KNOWLEDGE_LANGUAGES for path in sorted((root / lang).glob("*.md"))]
    db.execute(delete(DocumentChunk))
    db.execute(delete(Document))
    db.commit()

    total_chunks = 0
    for lang, path in files:
        text = path.read_text(encoding="utf-8")
        relative = f"{lang}/{path.name}"
        title = document_title(text, fallback=path.stem)
        doc = Document(title=title, path=relative, language=lang)
        db.add(doc)
        db.flush()
        chunks = chunk_markdown(text)
        embeddings = embed_texts([embedding_text(title, chunk) for chunk in chunks])
        for idx, (chunk, emb) in enumerate(zip(chunks, embeddings, strict=True)):
            db.add(
                DocumentChunk(
                    document_id=doc.id,
                    language=lang,
                    content=chunk.content,
                    heading=chunk.heading,
                    chunk_index=idx,
                    embedding=emb,
                )
            )
            total_chunks += 1
        db.commit()
        logger.info('"reindex_file","path":"%s","chunks":%s', relative, len(chunks))

    return {"documents": len(files), "chunks": total_chunks}
