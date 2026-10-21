"""listing contact first name + phone from seller profile

Revision ID: 004
Revises: 003
Create Date: 2026-04-16
"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "004"
down_revision: Union[str, None] = "003"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column("listings", sa.Column("contact_first_name", sa.String(100), nullable=False, server_default=""))
    op.add_column("listings", sa.Column("contact_phone", sa.String(32), nullable=False, server_default=""))
    op.execute(
        """
        UPDATE listings AS l
        SET
          contact_first_name = COALESCE(NULLIF(u.first_name, ''), 'Sprzedawca'),
          contact_phone = COALESCE(NULLIF(u.phone, ''), '')
        FROM users AS u
        WHERE u.id = l.owner_id
        """
    )


def downgrade() -> None:
    op.drop_column("listings", "contact_phone")
    op.drop_column("listings", "contact_first_name")
