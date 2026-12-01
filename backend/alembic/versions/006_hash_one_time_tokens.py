"""store email-verification and password-reset tokens as SHA-256 hashes

Existing plaintext tokens are hashed in place, so links already sent keep working.

Revision ID: 006
Revises: 005
Create Date: 2026-12-02
"""

from collections.abc import Sequence

from alembic import op

revision: str = "006"
down_revision: str | None = "005"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

_COLUMNS = (("email_verify_token", "email_verify_token_hash"), ("password_reset_token", "password_reset_token_hash"))


def upgrade() -> None:
    for old, new in _COLUMNS:
        op.alter_column("users", old, new_column_name=new)
        op.execute(f"ALTER INDEX ix_users_{old} RENAME TO ix_users_{new}")
        op.execute(f"UPDATE users SET {new} = encode(sha256(convert_to({new}, 'UTF8')), 'hex') WHERE {new} IS NOT NULL")


def downgrade() -> None:
    # Hashes cannot be turned back into tokens: outstanding links become invalid.
    for old, new in _COLUMNS:
        op.execute(f"UPDATE users SET {new} = NULL")
        op.execute(f"ALTER INDEX ix_users_{new} RENAME TO ix_users_{old}")
        op.alter_column("users", new, new_column_name=old)
