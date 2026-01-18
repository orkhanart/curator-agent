"""Add details column to sync_log table.

Revision ID: 003
Revises: 002
Create Date: 2026-01-17

Adds details column to sync_log table for storing JSON-encoded
sync operation details (errors, metadata, etc).
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = "003"
down_revision: Union[str, None] = "002"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Add details column to sync_log table."""
    with op.batch_alter_table("sync_log") as batch_op:
        batch_op.add_column(
            sa.Column("details", sa.Text(), nullable=True)
        )


def downgrade() -> None:
    """Remove details column from sync_log table."""
    with op.batch_alter_table("sync_log") as batch_op:
        batch_op.drop_column("details")
