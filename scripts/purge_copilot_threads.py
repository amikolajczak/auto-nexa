"""Delete copilot conversations that have been idle for a number of days (default 30).

    docker compose exec api python -m scripts.purge_copilot_threads
    docker compose exec api python -m scripts.purge_copilot_threads --days 7

Meant to run on a schedule (cron, a Kubernetes CronJob); see ADR 0010.
"""

from __future__ import annotations

import argparse
import sys
from datetime import timedelta
from pathlib import Path

# Local: repo/backend; Docker: code mounted at /app
_root = Path(__file__).resolve().parents[1]
_backend = _root / "backend"
sys.path.insert(0, str(_backend if _backend.exists() else _root))

from app.db.session import SessionLocal  # noqa: E402
from app.services.copilot_threads import purge_idle_threads  # noqa: E402


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--days", type=int, default=30, help="idle time after which a thread is deleted")
    args = parser.parse_args()
    if args.days < 1:
        parser.error("--days must be at least 1")

    with SessionLocal() as db:
        deleted = purge_idle_threads(db, timedelta(days=args.days))
    print(f"Deleted {deleted} copilot thread(s) idle for more than {args.days} day(s)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
