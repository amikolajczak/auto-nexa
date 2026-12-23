"""copilot conversations on the server: threads and their messages

The copilot used to receive the whole conversation from the client on every turn. Threads
are now stored here, each owned by a user, and the server reads the recent turns
itself (ADR 0010).

Revision ID: 017
Revises: 016
Create Date: 2026-12-23
"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "017"
down_revision: str | None = "016"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "copilot_threads",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("user_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )
    op.create_index("ix_copilot_threads_user_id", "copilot_threads", ["user_id"])
    # Retention sweeps delete threads idle for longer than a cutoff.
    op.create_index("ix_copilot_threads_updated_at", "copilot_threads", ["updated_at"])

    op.create_table(
        "copilot_messages",
        sa.Column("id", sa.BigInteger(), primary_key=True),
        sa.Column(
            "thread_id", sa.Uuid(), sa.ForeignKey("copilot_threads.id", ondelete="CASCADE"), nullable=False
        ),
        sa.Column("role", sa.String(16), nullable=False),
        sa.Column("content", sa.Text(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.CheckConstraint("role IN ('user', 'assistant')", name="ck_copilot_messages_role"),
    )
    op.create_index("ix_copilot_messages_thread_id_id", "copilot_messages", ["thread_id", "id"])


def downgrade() -> None:
    op.drop_table("copilot_messages")
    op.drop_table("copilot_threads")
