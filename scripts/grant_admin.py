"""Grant or revoke admin privileges for an existing user.

    docker compose exec api python -m scripts.grant_admin demo@example.com
    docker compose exec api python -m scripts.grant_admin demo@example.com --revoke

There is intentionally no API for this: an endpoint that grants admin rights would itself
need an admin, and shell access to the API container is the bootstrap trust boundary.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from sqlalchemy import select

# Local: repo/backend; Docker: code mounted at /app
_root = Path(__file__).resolve().parents[1]
_backend = _root / "backend"
sys.path.insert(0, str(_backend if _backend.exists() else _root))

from app.db.session import SessionLocal  # noqa: E402
from app.models.user import User  # noqa: E402


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("email", help="email of an existing user")
    parser.add_argument("--revoke", action="store_true", help="remove admin privileges instead")
    args = parser.parse_args()

    with SessionLocal() as db:
        user = db.scalars(select(User).where(User.email == args.email.lower())).first()
        if user is None:
            print(f"No user with email {args.email}", file=sys.stderr)
            return 1
        user.is_admin = not args.revoke
        db.commit()
        print(f"{user.email}: is_admin={user.is_admin}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
