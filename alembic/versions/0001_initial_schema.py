"""Initial CareerMatch AI SQLite schema.

Revision ID: 0001_initial_schema
Revises:
Create Date: 2026-11-29
"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "0001_initial_schema"
down_revision: Union[str, Sequence[str], None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "resumes",
        sa.Column("id", sa.String(length=64), nullable=False),
        sa.Column("original_filename", sa.String(length=255), nullable=False),
        sa.Column("stored_filename", sa.String(length=255), nullable=False),
        sa.Column("content_hash", sa.String(length=64), nullable=True),
        sa.Column("extracted_text", sa.Text(), nullable=False),
        sa.Column("pages_json", sa.JSON(), nullable=False),
        sa.Column("page_count", sa.Integer(), nullable=False),
        sa.Column("extracted_skills", sa.JSON(), nullable=False),
        sa.Column("processing_status", sa.String(length=32), nullable=False),
        sa.Column("error_message", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("stored_filename"),
    )
    op.create_index("ix_resumes_content_hash", "resumes", ["content_hash"])
    op.create_index("ix_resumes_created_at", "resumes", ["created_at"])

    op.create_table(
        "job_descriptions",
        sa.Column("id", sa.String(length=64), nullable=False),
        sa.Column("title", sa.String(length=200), nullable=False),
        sa.Column("company", sa.String(length=200), nullable=True),
        sa.Column("description_text", sa.Text(), nullable=False),
        sa.Column("extracted_skills", sa.JSON(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_job_descriptions_title", "job_descriptions", ["title"])
    op.create_index("ix_job_descriptions_created_at", "job_descriptions", ["created_at"])

    op.create_table(
        "matching_analyses",
        sa.Column("id", sa.String(length=64), nullable=False),
        sa.Column("resume_id", sa.String(length=64), nullable=False),
        sa.Column("job_id", sa.String(length=64), nullable=False),
        sa.Column("tfidf_score", sa.Float(), nullable=False),
        sa.Column("semantic_score", sa.Float(), nullable=True),
        sa.Column("combined_score", sa.Float(), nullable=False),
        sa.Column("scoring_method", sa.String(length=32), nullable=False),
        sa.Column("semantic_available", sa.Boolean(), nullable=False),
        sa.Column("fallback_warning", sa.Text(), nullable=True),
        sa.Column("matching_skills", sa.JSON(), nullable=False),
        sa.Column("missing_skills", sa.JSON(), nullable=False),
        sa.Column("additional_skills", sa.JSON(), nullable=False),
        sa.Column("partial_matches", sa.JSON(), nullable=False),
        sa.Column("categorized_skills", sa.JSON(), nullable=False),
        sa.Column("recommendations", sa.JSON(), nullable=False),
        sa.Column("score_explanation", sa.Text(), nullable=False),
        sa.Column("status", sa.String(length=32), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["job_id"], ["job_descriptions.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["resume_id"], ["resumes.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_matching_analyses_resume_id", "matching_analyses", ["resume_id"])
    op.create_index("ix_matching_analyses_job_id", "matching_analyses", ["job_id"])
    op.create_index("ix_matching_analyses_combined_score", "matching_analyses", ["combined_score"])
    op.create_index("ix_matching_analyses_scoring_method", "matching_analyses", ["scoring_method"])
    op.create_index("ix_matching_analyses_created_at", "matching_analyses", ["created_at"])
    op.create_index("ix_matching_analyses_resume_job", "matching_analyses", ["resume_id", "job_id"])

    op.create_table(
        "skill_gaps",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("analysis_id", sa.String(length=64), nullable=False),
        sa.Column("missing_skill", sa.String(length=120), nullable=False),
        sa.Column("skill_category", sa.String(length=80), nullable=False),
        sa.Column("priority", sa.String(length=32), nullable=False),
        sa.Column("priority_reason", sa.Text(), nullable=False),
        sa.Column("why_it_matters", sa.Text(), nullable=False),
        sa.Column("learning_recommendation", sa.Text(), nullable=False),
        sa.Column("suggested_project", sa.Text(), nullable=False),
        sa.ForeignKeyConstraint(["analysis_id"], ["matching_analyses.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_skill_gaps_analysis_id", "skill_gaps", ["analysis_id"])
    op.create_index("ix_skill_gaps_priority", "skill_gaps", ["priority"])


def downgrade() -> None:
    op.drop_table("skill_gaps")
    op.drop_table("matching_analyses")
    op.drop_table("job_descriptions")
    op.drop_table("resumes")
