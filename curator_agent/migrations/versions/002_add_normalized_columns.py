"""Add normalized columns for deduplication.

Revision ID: 002
Revises: 001
Create Date: 2026-01-17

Adds normalized_title and normalized_url columns to opportunities table
for efficient indexed deduplication queries.
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = "002"
down_revision: Union[str, None] = "001"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Add normalized columns and indexes."""
    # SQLite requires batch mode for ALTER TABLE
    with op.batch_alter_table("opportunities") as batch_op:
        # Add normalized columns if they don't exist
        batch_op.add_column(
            sa.Column("normalized_title", sa.String(500), nullable=True)
        )
        batch_op.add_column(
            sa.Column("normalized_url", sa.String(500), nullable=True)
        )

    # Create indexes for the new columns
    op.create_index(
        "idx_opp_normalized_title",
        "opportunities",
        ["normalized_title"],
        if_not_exists=True,
    )
    op.create_index(
        "idx_opp_normalized_url",
        "opportunities",
        ["normalized_url"],
        if_not_exists=True,
    )

    # Add missing index on applications.opportunity_id
    with op.batch_alter_table("applications") as batch_op:
        pass  # Just to ensure batch mode is used

    op.create_index(
        "idx_app_opportunity_id",
        "applications",
        ["opportunity_id"],
        if_not_exists=True,
    )


def downgrade() -> None:
    """Remove normalized columns and indexes."""
    op.drop_index("idx_opp_normalized_title", table_name="opportunities")
    op.drop_index("idx_opp_normalized_url", table_name="opportunities")
    op.drop_index("idx_app_opportunity_id", table_name="applications")

    with op.batch_alter_table("opportunities") as batch_op:
        batch_op.drop_column("normalized_title")
        batch_op.drop_column("normalized_url")
