"""Initial schema with all tables and indexes.

Revision ID: 001
Revises: None
Create Date: 2026-01-17

This migration creates the complete initial schema for Curator Agent.
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = "001"
down_revision: Union[str, None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Create all tables and indexes."""

    # Opportunities table
    op.create_table(
        "opportunities",
        sa.Column("id", sa.String(8), primary_key=True),
        sa.Column("notion_id", sa.String(36), nullable=True),
        sa.Column("title", sa.Text(), nullable=False),
        sa.Column("type", sa.String(50), nullable=False),
        sa.Column("org_name", sa.Text(), nullable=True),
        sa.Column("org_url", sa.Text(), nullable=True),
        sa.Column("org_location", sa.Text(), nullable=True),
        sa.Column("org_country", sa.String(100), nullable=True),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("benefits", sa.Text(), nullable=True),
        sa.Column("tags", sa.Text(), nullable=True),
        sa.Column("deadline", sa.DateTime(), nullable=True),
        sa.Column("notification_date", sa.DateTime(), nullable=True),
        sa.Column("event_start", sa.DateTime(), nullable=True),
        sa.Column("event_end", sa.DateTime(), nullable=True),
        sa.Column("is_rolling", sa.Boolean(), default=False),
        sa.Column("relevance_score", sa.Float(), default=0.5),
        sa.Column("matching_tags", sa.Text(), nullable=True),
        sa.Column("relevance_notes", sa.Text(), nullable=True),
        sa.Column("source_url", sa.Text(), nullable=True),
        sa.Column("normalized_url", sa.String(500), nullable=True),
        sa.Column("discovered_by", sa.String(50), nullable=True),
        sa.Column("normalized_title", sa.String(500), nullable=True),
        sa.Column("last_checked", sa.DateTime(), nullable=True),
        sa.Column("url_status", sa.String(20), nullable=True),
        sa.Column("status", sa.String(20), default="new"),
        sa.Column("notion_synced_at", sa.DateTime(), nullable=True),
        sa.Column("created_at", sa.DateTime(), nullable=False, server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(), nullable=False, server_default=sa.func.now()),
    )

    # Opportunity indexes
    op.create_index("idx_opp_deadline", "opportunities", ["deadline"])
    op.create_index("idx_opp_status", "opportunities", ["status"])
    op.create_index("idx_opp_type", "opportunities", ["type"])
    op.create_index("idx_opp_relevance", "opportunities", ["relevance_score"])
    op.create_index("idx_opp_normalized_title", "opportunities", ["normalized_title"])
    op.create_index("idx_opp_normalized_url", "opportunities", ["normalized_url"])
    op.create_index("idx_opp_source_url", "opportunities", ["source_url"])

    # Sources table
    op.create_table(
        "sources",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("name", sa.Text(), nullable=False),
        sa.Column("url", sa.Text(), nullable=False, unique=True),
        sa.Column("category", sa.String(50), nullable=True),
        sa.Column("region", sa.Text(), nullable=True),
        sa.Column("verified", sa.Boolean(), default=False),
        sa.Column("last_verified", sa.DateTime(), nullable=True),
        sa.Column("current_calls", sa.Text(), nullable=True),
        sa.Column("notion_id", sa.String(36), nullable=True),
        sa.Column("created_at", sa.DateTime(), nullable=False, server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(), nullable=False, server_default=sa.func.now()),
    )

    # Directories table
    op.create_table(
        "directories",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("name", sa.Text(), nullable=False),
        sa.Column("url", sa.Text(), nullable=False, unique=True),
        sa.Column("type", sa.String(50), nullable=True),
        sa.Column("check_frequency", sa.String(20), nullable=True),
        sa.Column("verified", sa.Boolean(), default=False),
        sa.Column("notion_id", sa.String(36), nullable=True),
        sa.Column("created_at", sa.DateTime(), nullable=False, server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(), nullable=False, server_default=sa.func.now()),
    )

    # Applications table
    op.create_table(
        "applications",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column(
            "opportunity_id",
            sa.String(8),
            sa.ForeignKey("opportunities.id"),
            nullable=True,
        ),
        sa.Column("opportunity_name", sa.Text(), nullable=True),
        sa.Column("organization", sa.Text(), nullable=True),
        sa.Column("deadline", sa.DateTime(), nullable=True),
        sa.Column("submitted_date", sa.DateTime(), nullable=True),
        sa.Column("notification_date", sa.DateTime(), nullable=True),
        sa.Column("status", sa.String(20), default="researching"),
        sa.Column("materials", sa.Text(), nullable=True),
        sa.Column("portal_url", sa.Text(), nullable=True),
        sa.Column("confirmation_number", sa.String(100), nullable=True),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(), nullable=False, server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(), nullable=False, server_default=sa.func.now()),
    )

    # Application indexes
    op.create_index("idx_app_deadline", "applications", ["deadline"])
    op.create_index("idx_app_status", "applications", ["status"])
    op.create_index("idx_app_opportunity_id", "applications", ["opportunity_id"])

    # Query history table
    op.create_table(
        "query_history",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("category", sa.String(50), nullable=True),
        sa.Column("query_hash", sa.String(32), nullable=True),
        sa.Column("query_text", sa.Text(), nullable=True),
        sa.Column("used_at", sa.DateTime(), server_default=sa.func.now()),
    )

    # Research sessions table
    op.create_table(
        "research_sessions",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("category", sa.String(50), nullable=True),
        sa.Column("started_at", sa.DateTime(), nullable=True),
        sa.Column("completed_at", sa.DateTime(), nullable=True),
        sa.Column("status", sa.String(20), nullable=True),
        sa.Column("found", sa.Integer(), default=0),
        sa.Column("verified", sa.Integer(), default=0),
        sa.Column("added", sa.Integer(), default=0),
        sa.Column("duplicates", sa.Integer(), default=0),
        sa.Column("notes", sa.Text(), nullable=True),
    )

    # Sync log table
    op.create_table(
        "sync_log",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("direction", sa.String(10), nullable=True),
        sa.Column("entity_type", sa.String(50), nullable=True),
        sa.Column("entity_id", sa.String(50), nullable=True),
        sa.Column("action", sa.String(20), nullable=True),
        sa.Column("synced_at", sa.DateTime(), server_default=sa.func.now()),
    )

    # Settings table
    op.create_table(
        "settings",
        sa.Column("key", sa.String(100), primary_key=True),
        sa.Column("value", sa.Text(), nullable=True),
        sa.Column("updated_at", sa.DateTime(), server_default=sa.func.now()),
    )


def downgrade() -> None:
    """Drop all tables."""
    op.drop_table("settings")
    op.drop_table("sync_log")
    op.drop_table("research_sessions")
    op.drop_table("query_history")
    op.drop_table("applications")
    op.drop_table("directories")
    op.drop_table("sources")
    op.drop_table("opportunities")
