import logging
import re
from pathlib import Path

from sqlalchemy import delete
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.models.document import Document, DocumentChunk
from app.rag.embeddings import embed_texts

logger = logging.getLogger(__name__)


def chunk_markdown(text: str, max_chars: int = 800) -> list[tuple[str | None, str]]:
    sections: list[tuple[str | None, str]] = []
    parts = re.split(r"(?m)^(#{1,3}\s+.+)$", text)
    heading: str | None = None
    buffer = ""
    for part in parts:
        if re.match(r"^#{1,3}\s+", part or ""):
            if buffer.strip():
                sections.extend(_split_block(heading, buffer.strip(), max_chars))
            heading = part.strip("# ").strip()
            buffer = ""
        else:
            buffer += part or ""
    if buffer.strip():
        sections.extend(_split_block(heading, buffer.strip(), max_chars))
    return sections or [(None, text[:max_chars])]


def _split_block(heading: str | None, body: str, max_chars: int) -> list[tuple[str | None, str]]:
    if len(body) <= max_chars:
        return [(heading, body)]
    out: list[tuple[str | None, str]] = []
    start = 0
    while start < len(body):
        end = min(start + max_chars, len(body))
        out.append((heading, body[start:end]))
        start = end - 100 if end < len(body) else end
        if start < 0:
            start = 0
    return out


def reindex_knowledge(db: Session, knowledge_dir: str | None = None) -> dict:
    settings = get_settings()
    root = Path(knowledge_dir or settings.knowledge_dir)
    if not root.exists():
        raise FileNotFoundError(f"Knowledge dir not found: {root}")

    files = sorted(root.glob("*.md"))
    db.execute(delete(DocumentChunk))
    db.execute(delete(Document))
    db.commit()

    total_chunks = 0
    for path in files:
        title = path.stem.replace("_", " ").title()
        text = path.read_text(encoding="utf-8")
        doc = Document(title=title, path=str(path.name))
        db.add(doc)
        db.flush()
        chunks = chunk_markdown(text)
        contents = [c[1] for c in chunks]
        embeddings = embed_texts(contents)
        for idx, ((heading, content), emb) in enumerate(zip(chunks, embeddings, strict=True)):
            db.add(
                DocumentChunk(
                    document_id=doc.id,
                    content=content,
                    heading=heading,
                    chunk_index=idx,
                    embedding=emb,
                )
            )
            total_chunks += 1
        db.commit()
        logger.info('"reindex_file","path":"%s","chunks":%s', path.name, len(chunks))

    return {"documents": len(files), "chunks": total_chunks}
