"""Add optional session_id columns for public demo session isolation."""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "0003_demo_session_isolation"
down_revision: Union[str, Sequence[str], None] = "0002_resume_improvement_reports"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Add nullable indexed session_id column to demo-scoped tables."""
    for table in (
        "resumes",
        "job_descriptions",
        "matching_analyses",
        "resume_improvement_reports",
    ):
        op.add_column(table, sa.Column("session_id", sa.String(length=64), nullable=True))
        op.create_index(f"ix_{table}_session_id", table, ["session_id"], unique=False)


def downgrade() -> None:
    """Drop session_id columns and indexes."""
    for table in (
        "resume_improvement_reports",
        "matching_analyses",
        "job_descriptions",
        "resumes",
    ):
        op.drop_index(f"ix_{table}_session_id", table_name=table)
        op.drop_column(table, "session_id")
