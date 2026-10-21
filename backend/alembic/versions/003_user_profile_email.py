"""user profile + email verification / password reset

Revision ID: 003
Revises: 002
Create Date: 2026-04-16
"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "003"
down_revision: Union[str, None] = "002"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column("users", sa.Column("first_name", sa.String(100), nullable=False, server_default=""))
    op.add_column("users", sa.Column("last_name", sa.String(100), nullable=False, server_default=""))
    op.add_column("users", sa.Column("phone", sa.String(32), nullable=False, server_default=""))
    op.add_column("users", sa.Column("email_verified", sa.Boolean(), nullable=False, server_default=sa.text("false")))
    op.add_column("users", sa.Column("email_verify_token", sa.String(64), nullable=True))
    op.add_column("users", sa.Column("email_verify_expires", sa.DateTime(timezone=True), nullable=True))
    op.add_column("users", sa.Column("password_reset_token", sa.String(64), nullable=True))
    op.add_column("users", sa.Column("password_reset_expires", sa.DateTime(timezone=True), nullable=True))
    op.create_index("ix_users_email_verify_token", "users", ["email_verify_token"])
    op.create_index("ix_users_password_reset_token", "users", ["password_reset_token"])
    # Existing demo accounts can log in without re-verifying
    op.execute("UPDATE users SET email_verified = true, first_name = 'Demo', last_name = 'User', phone = '+48123456789'")


def downgrade() -> None:
    op.drop_index("ix_users_password_reset_token", table_name="users")
    op.drop_index("ix_users_email_verify_token", table_name="users")
    for col in (
        "password_reset_expires",
        "password_reset_token",
        "email_verify_expires",
        "email_verify_token",
        "email_verified",
        "phone",
        "last_name",
        "first_name",
    ):
        op.drop_column("users", col)
