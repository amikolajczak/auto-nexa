from fastapi import APIRouter, Depends
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.api.deps import require_admin
from app.api.errors import ApiError, ErrorCode
from app.db.session import get_db
from app.models.document import Document, DocumentChunk
from app.rag.ingest import reindex_knowledge

# Every route here is operational (reindexing spends embedding budget and rewrites the
# knowledge base), so authorization is enforced once at the router level.
router = APIRouter(prefix="/admin", tags=["admin"], dependencies=[Depends(require_admin)])


@router.post("/reindex")
def reindex(db: Session = Depends(get_db)) -> dict:
    try:
        result = reindex_knowledge(db)
    except FileNotFoundError as exc:
        raise ApiError(404, ErrorCode.KNOWLEDGE_DIR_MISSING, str(exc)) from exc
    return {"status": "ok", **result}


@router.get("/documents")
def list_documents(db: Session = Depends(get_db)) -> dict:
    docs = db.scalars(select(Document).order_by(Document.id)).all()
    chunk_count = db.scalar(select(func.count()).select_from(DocumentChunk)) or 0
    return {
        "documents": [{"id": d.id, "title": d.title, "path": d.path} for d in docs],
        "chunk_count": chunk_count,
    }
