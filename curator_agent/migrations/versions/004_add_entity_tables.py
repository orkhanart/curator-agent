"""Add entity tables for Institution, Event, Contact, Partnership.

Revision ID: 004
Revises: 003
Create Date: 2026-01-17

Implements PRD-008: Entity Model Refactoring
- Creates institutions table for museums, galleries, art centers
- Creates events table for festivals, biennales, conferences, fairs
- Creates contacts table for curators, gallerists, directors
- Creates partnerships table for tech residencies, brand collaborations
- Adds foreign keys from opportunities to institutions and events
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = "004"
down_revision: Union[str, None] = "003"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Create new entity tables and add relationships."""
    # Create institutions table
    op.create_table(
        "institutions",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("notion_id", sa.String(36), nullable=True),
        sa.Column("name", sa.Text(), nullable=False),
        sa.Column("type", sa.String(50), nullable=False),
        sa.Column("city", sa.String(100), nullable=True),
        sa.Column("country", sa.String(100), nullable=True),
        sa.Column("address", sa.Text(), nullable=True),
        sa.Column("website", sa.Text(), nullable=True),
        sa.Column("email", sa.String(255), nullable=True),
        sa.Column("phone", sa.String(50), nullable=True),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("focus_areas", sa.Text(), nullable=True),
        sa.Column("year_founded", sa.Integer(), nullable=True),
        sa.Column("relevance_score", sa.Float(), default=0.5),
        sa.Column("relevance_notes", sa.Text(), nullable=True),
        sa.Column("status", sa.String(20), default="new"),
        sa.Column("last_verified", sa.DateTime(), nullable=True),
        sa.Column("verified", sa.Boolean(), default=False),
        sa.Column("created_at", sa.DateTime(), nullable=False, server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(), nullable=False, server_default=sa.func.now()),
    )

    # Create indexes for institutions
    op.create_index("idx_inst_type", "institutions", ["type"])
    op.create_index("idx_inst_country", "institutions", ["country"])
    op.create_index("idx_inst_relevance", "institutions", ["relevance_score"])

    # Create events table
    op.create_table(
        "events",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("notion_id", sa.String(36), nullable=True),
        sa.Column("name", sa.Text(), nullable=False),
        sa.Column("type", sa.String(50), nullable=False),
        sa.Column("institution_id", sa.Integer(), sa.ForeignKey("institutions.id"), nullable=True),
        sa.Column("city", sa.String(100), nullable=True),
        sa.Column("country", sa.String(100), nullable=True),
        sa.Column("venue", sa.Text(), nullable=True),
        sa.Column("start_date", sa.DateTime(), nullable=True),
        sa.Column("end_date", sa.DateTime(), nullable=True),
        sa.Column("is_recurring", sa.Boolean(), default=False),
        sa.Column("recurrence_pattern", sa.String(50), nullable=True),
        sa.Column("edition", sa.String(50), nullable=True),
        sa.Column("website", sa.Text(), nullable=True),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("theme", sa.Text(), nullable=True),
        sa.Column("focus_areas", sa.Text(), nullable=True),
        sa.Column("has_open_call", sa.Boolean(), default=False),
        sa.Column("open_call_deadline", sa.DateTime(), nullable=True),
        sa.Column("relevance_score", sa.Float(), default=0.5),
        sa.Column("status", sa.String(20), default="new"),
        sa.Column("created_at", sa.DateTime(), nullable=False, server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(), nullable=False, server_default=sa.func.now()),
    )

    # Create indexes for events
    op.create_index("idx_event_type", "events", ["type"])
    op.create_index("idx_event_start", "events", ["start_date"])
    op.create_index("idx_event_country", "events", ["country"])

    # Create contacts table
    op.create_table(
        "contacts",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("notion_id", sa.String(36), nullable=True),
        sa.Column("name", sa.Text(), nullable=False),
        sa.Column("role", sa.String(100), nullable=False),
        sa.Column("institution_id", sa.Integer(), sa.ForeignKey("institutions.id"), nullable=True),
        sa.Column("organization_name", sa.Text(), nullable=True),
        sa.Column("email", sa.String(255), nullable=True),
        sa.Column("phone", sa.String(50), nullable=True),
        sa.Column("website", sa.Text(), nullable=True),
        sa.Column("linkedin", sa.Text(), nullable=True),
        sa.Column("instagram", sa.Text(), nullable=True),
        sa.Column("twitter", sa.Text(), nullable=True),
        sa.Column("bio", sa.Text(), nullable=True),
        sa.Column("focus_areas", sa.Text(), nullable=True),
        sa.Column("location", sa.String(100), nullable=True),
        sa.Column("relevance_score", sa.Float(), default=0.5),
        sa.Column("relevance_notes", sa.Text(), nullable=True),
        sa.Column("status", sa.String(20), default="new"),
        sa.Column("last_contact", sa.DateTime(), nullable=True),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(), nullable=False, server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(), nullable=False, server_default=sa.func.now()),
    )

    # Create indexes for contacts
    op.create_index("idx_contact_role", "contacts", ["role"])
    op.create_index("idx_contact_relevance", "contacts", ["relevance_score"])

    # Create partnerships table
    op.create_table(
        "partnerships",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("notion_id", sa.String(36), nullable=True),
        sa.Column("name", sa.Text(), nullable=False),
        sa.Column("organization", sa.Text(), nullable=False),
        sa.Column("type", sa.String(50), nullable=False),
        sa.Column("website", sa.Text(), nullable=True),
        sa.Column("contact_email", sa.String(255), nullable=True),
        sa.Column("contact_person", sa.Text(), nullable=True),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("benefits", sa.Text(), nullable=True),
        sa.Column("requirements", sa.Text(), nullable=True),
        sa.Column("has_application", sa.Boolean(), default=False),
        sa.Column("application_url", sa.Text(), nullable=True),
        sa.Column("deadline", sa.DateTime(), nullable=True),
        sa.Column("is_rolling", sa.Boolean(), default=False),
        sa.Column("relevance_score", sa.Float(), default=0.5),
        sa.Column("status", sa.String(20), default="new"),
        sa.Column("created_at", sa.DateTime(), nullable=False, server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(), nullable=False, server_default=sa.func.now()),
    )

    # Create indexes for partnerships
    op.create_index("idx_partner_type", "partnerships", ["type"])
    op.create_index("idx_partner_deadline", "partnerships", ["deadline"])

    # Add foreign keys to opportunities table
    with op.batch_alter_table("opportunities") as batch_op:
        batch_op.add_column(
            sa.Column("institution_id", sa.Integer(), nullable=True)
        )
        batch_op.add_column(
            sa.Column("event_id", sa.Integer(), nullable=True)
        )

    # Note: SQLite doesn't support adding foreign key constraints to existing tables
    # The constraints are defined in the model but not enforced at DB level for SQLite


def downgrade() -> None:
    """Remove entity tables and relationships."""
    # Remove columns from opportunities
    with op.batch_alter_table("opportunities") as batch_op:
        batch_op.drop_column("institution_id")
        batch_op.drop_column("event_id")

    # Drop indexes
    op.drop_index("idx_partner_type", table_name="partnerships")
    op.drop_index("idx_partner_deadline", table_name="partnerships")
    op.drop_index("idx_contact_role", table_name="contacts")
    op.drop_index("idx_contact_relevance", table_name="contacts")
    op.drop_index("idx_event_type", table_name="events")
    op.drop_index("idx_event_start", table_name="events")
    op.drop_index("idx_event_country", table_name="events")
    op.drop_index("idx_inst_type", table_name="institutions")
    op.drop_index("idx_inst_country", table_name="institutions")
    op.drop_index("idx_inst_relevance", table_name="institutions")

    # Drop tables in reverse order (due to foreign keys)
    op.drop_table("partnerships")
    op.drop_table("contacts")
    op.drop_table("events")
    op.drop_table("institutions")
