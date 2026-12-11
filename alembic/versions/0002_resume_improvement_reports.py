"""Add resume_improvement_reports table.

Revision ID: 0002_resume_improvement_reports
Revises: 0001_initial_schema
Create Date: 2026-11-29
"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "0002_resume_improvement_reports"
down_revision: Union[str, Sequence[str], None] = "0001_initial_schema"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "resume_improvement_reports",
        sa.Column("id", sa.String(length=64), nullable=False),
        sa.Column("resume_id", sa.String(length=64), nullable=False),
        sa.Column("analysis_id", sa.String(length=64), nullable=True),
        sa.Column("job_id", sa.String(length=64), nullable=True),
        sa.Column("overall_quality_score", sa.Float(), nullable=False),
        sa.Column("score_breakdown", sa.JSON(), nullable=False),
        sa.Column("strengths", sa.JSON(), nullable=False),
        sa.Column("weaknesses", sa.JSON(), nullable=False),
        sa.Column("recommendations", sa.JSON(), nullable=False),
        sa.Column("bullet_improvements", sa.JSON(), nullable=False),
        sa.Column("learning_roadmap", sa.JSON(), nullable=False),
        sa.Column("scoring_methodology", sa.Text(), nullable=False),
        sa.Column("scoring_method", sa.String(length=32), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["analysis_id"], ["matching_analyses.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["job_id"], ["job_descriptions.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["resume_id"], ["resumes.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_resume_improvement_reports_resume_id", "resume_improvement_reports", ["resume_id"])
    op.create_index("ix_resume_improvement_reports_analysis_id", "resume_improvement_reports", ["analysis_id"])
    op.create_index("ix_resume_improvement_reports_job_id", "resume_improvement_reports", ["job_id"])
    op.create_index("ix_resume_improvement_reports_created_at", "resume_improvement_reports", ["created_at"])


def downgrade() -> None:
    op.drop_table("resume_improvement_reports")
