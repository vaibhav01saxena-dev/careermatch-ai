"""Add demo_sessions table for server-issued anonymous visitor sessions.

Revision ID: 0004_demo_sessions_table
Revises: 0003_demo_session_isolation
Create Date: 2026-12-11
"""

from alembic import op
import sqlalchemy as sa

revision = "0004_demo_sessions_table"
down_revision = "0003_demo_session_isolation"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "demo_sessions",
        sa.Column("id", sa.String(length=64), primary_key=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("last_seen_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_demo_sessions_expires_at", "demo_sessions", ["expires_at"])


def downgrade() -> None:
    op.drop_index("ix_demo_sessions_expires_at", table_name="demo_sessions")
    op.drop_table("demo_sessions")
