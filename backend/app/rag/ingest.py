"""Knowledge-base indexing: incremental, and atomic from the reader's point of view.

1. Read every Markdown file and hash it together with the chunker version and the embedding
   model, so a change to any of the three re-embeds the document.
2. Chunk and embed new or changed documents *before* touching the database. If embedding
   fails (model download, API error), nothing has been modified.
3. Apply removals, replacements and additions in one transaction with a single commit.
   Readers see either the old index or the new one, never a half-built one.

Unchanged documents are skipped, so the reindex that runs on every start is cheap.
"""

import hashlib
import json
from dataclasses import dataclass
from pathlib import Path

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.logging import get_logger
from app.models.document import Document, DocumentChunk
from app.rag.chunking import CHUNKER_VERSION, Chunk, chunk_markdown, embedding_text
from app.rag.embeddings import describe_embeddings, embed_texts
from app.rag.languages import KNOWLEDGE_LANGUAGES

logger = get_logger(__name__)


@dataclass(frozen=True)
class _PreparedDocument:
    path: str
    language: str
    title: str
    content_hash: str
    chunks: list[Chunk]
    embeddings: list[list[float]]


def document_title(text: str, fallback: str) -> str:
    """The document's first-level heading, so titles shown as sources are in the document's language."""
    for line in text.splitlines():
        if line.startswith("# "):
            return line[2:].strip()
    return fallback


def content_hash(text: str) -> str:
    fingerprint = json.dumps({"chunker": CHUNKER_VERSION, "embeddings": describe_embeddings()}, sort_keys=True)
    return hashlib.sha256(f"{fingerprint}\n{text}".encode()).hexdigest()


def reindex_knowledge(db: Session, knowledge_dir: str | None = None, *, force: bool = False) -> dict[str, int]:
    """Bring the index in line with the Markdown files; `force` re-embeds unchanged documents too."""
    root = Path(knowledge_dir or get_settings().knowledge_dir)
    if not root.exists():
        raise FileNotFoundError(f"Knowledge dir not found: {root}")

    files = {
        f"{lang}/{path.name}": (lang, path)
        for lang in KNOWLEDGE_LANGUAGES
        for path in sorted((root / lang).glob("*.md"))
    }
    existing = {doc.path: doc for doc in db.scalars(select(Document))}

    prepared: list[_PreparedDocument] = []
    for relative, (lang, path) in files.items():
        text = path.read_text(encoding="utf-8")
        digest = content_hash(text)
        current = existing.get(relative)
        if current is not None and current.content_hash == digest and not force:
            continue
        title = document_title(text, fallback=path.stem)
        chunks = chunk_markdown(text)
        embeddings = embed_texts([embedding_text(title, chunk) for chunk in chunks])
        prepared.append(_PreparedDocument(relative, lang, title, digest, chunks, embeddings))

    removed = [doc for path, doc in existing.items() if path not in files]
    try:
        for doc in removed:
            db.delete(doc)
        for item in prepared:
            _write(db, existing.get(item.path), item)
        db.commit()
    except Exception:
        db.rollback()
        raise

    for item in prepared:
        logger.info("reindex_file", path=item.path, chunks=len(item.chunks))
    return {
        "documents": len(files),
        "embedded": len(prepared),
        "unchanged": len(files) - len(prepared),
        "removed": len(removed),
        "chunks": sum(len(item.chunks) for item in prepared),
    }


def _write(db: Session, doc: Document | None, item: _PreparedDocument) -> None:
    if doc is None:
        doc = Document(path=item.path, language=item.language, title=item.title, content_hash=item.content_hash)
        db.add(doc)
        db.flush()
    else:
        doc.title, doc.content_hash = item.title, item.content_hash
        db.execute(delete(DocumentChunk).where(DocumentChunk.document_id == doc.id))
    for index, (chunk, embedding) in enumerate(zip(item.chunks, item.embeddings, strict=True)):
        db.add(
            DocumentChunk(
                document_id=doc.id,
                language=item.language,
                content=chunk.content,
                heading=chunk.heading,
                chunk_index=index,
                embedding=embedding,
            )
        )
