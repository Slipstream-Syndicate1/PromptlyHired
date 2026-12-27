"""add is_demo to users

Revision ID: d9e2b7a4c1f6
Revises: 0f4a5a6cd7fe
Create Date: 2026-12-27 00:00:00.000000

"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "d9e2b7a4c1f6"
down_revision: Union[str, None] = "0f4a5a6cd7fe"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "users",
        sa.Column("is_demo", sa.Boolean(), nullable=False, server_default=sa.false()),
    )


def downgrade() -> None:
    op.drop_column("users", "is_demo")
