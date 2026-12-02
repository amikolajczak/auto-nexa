"""Bring the knowledge-base index in line with knowledge/ (incremental; see app/rag/ingest.py).

    docker compose exec api python -m scripts.reindex_knowledge
    python -m scripts.reindex_knowledge --force    # re-embed every document

Runs as part of the `release` job in production, after migrations.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

# Local: repo/backend; Docker: code at /app
_root = Path(__file__).resolve().parents[1]
_backend = _root / "backend"
sys.path.insert(0, str(_backend if _backend.exists() else _root))

from app.core.config import get_settings  # noqa: E402
from app.core.logging import get_logger, setup_logging  # noqa: E402
from app.db.session import SessionLocal  # noqa: E402
from app.rag.ingest import reindex_knowledge  # noqa: E402


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--force", action="store_true", help="re-embed unchanged documents too")
    args = parser.parse_args()

    setup_logging(get_settings().log_format)
    with SessionLocal() as db:
        result = reindex_knowledge(db, force=args.force)
    get_logger("scripts.reindex_knowledge").info("knowledge_reindexed", **result)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
