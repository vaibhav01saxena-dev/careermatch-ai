"""Add pending_uploads and pending_storage_deletions tables for retryable cleanup.

Revision ID: 0006_serverless_cleanup_tracking
Revises: 0005_rate_limit_buckets
Create Date: 2026-12-24
"""

from alembic import op
import sqlalchemy as sa

revision = "0006_serverless_cleanup_tracking"
down_revision = "0005_rate_limit_buckets"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "pending_uploads",
        sa.Column("document_id", sa.String(length=64), primary_key=True),
        sa.Column("session_id", sa.String(length=64), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_pending_uploads_session_id", "pending_uploads", ["session_id"])
    op.create_index("ix_pending_uploads_expires_at", "pending_uploads", ["expires_at"])

    op.create_table(
        "pending_storage_deletions",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("session_id", sa.String(length=64), nullable=False),
        sa.Column("document_id", sa.String(length=64), nullable=False),
        sa.Column("kind", sa.String(length=32), nullable=False, server_default="resume"),
        sa.Column("attempts", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("last_error", sa.String(length=200), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index(
        "ix_pending_storage_deletions_session_id",
        "pending_storage_deletions",
        ["session_id"],
    )
    op.create_index(
        "ix_pending_storage_deletions_document_id",
        "pending_storage_deletions",
        ["document_id"],
    )
    op.create_index(
        "ix_pending_storage_deletions_updated_at",
        "pending_storage_deletions",
        ["updated_at"],
    )


def downgrade() -> None:
    op.drop_index(
        "ix_pending_storage_deletions_updated_at",
        table_name="pending_storage_deletions",
    )
    op.drop_index(
        "ix_pending_storage_deletions_document_id",
        table_name="pending_storage_deletions",
    )
    op.drop_index(
        "ix_pending_storage_deletions_session_id",
        table_name="pending_storage_deletions",
    )
    op.drop_table("pending_storage_deletions")
    op.drop_index("ix_pending_uploads_expires_at", table_name="pending_uploads")
    op.drop_index("ix_pending_uploads_session_id", table_name="pending_uploads")
    op.drop_table("pending_uploads")
