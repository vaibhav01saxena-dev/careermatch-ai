"""Add rate_limit_buckets table for serverless-safe DB-backed rate limiting.

Revision ID: 0005_rate_limit_buckets
Revises: 0004_demo_sessions_table
Create Date: 2026-12-24
"""

from alembic import op
import sqlalchemy as sa

revision = "0005_rate_limit_buckets"
down_revision = "0004_demo_sessions_table"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "rate_limit_buckets",
        sa.Column("key", sa.String(length=128), primary_key=True),
        sa.Column("window_start", sa.DateTime(timezone=True), nullable=False),
        sa.Column("count", sa.Integer(), nullable=False, server_default="1"),
    )
    op.create_index(
        "ix_rate_limit_buckets_window_start",
        "rate_limit_buckets",
        ["window_start"],
    )


def downgrade() -> None:
    op.drop_index("ix_rate_limit_buckets_window_start", table_name="rate_limit_buckets")
    op.drop_table("rate_limit_buckets")
