"""SQLAlchemy ORM models for CareerMatch AI persistence."""

from datetime import datetime, timezone

from sqlalchemy import (
    JSON,
    Boolean,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from backend.app.db.session import Base


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


class Resume(Base):
    """Persisted resume PDF metadata, extracted text, and skills."""

    __tablename__ = "resumes"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    original_filename: Mapped[str] = mapped_column(String(255), nullable=False)
    stored_filename: Mapped[str] = mapped_column(
        String(255), nullable=False, unique=True
    )
    content_hash: Mapped[str | None] = mapped_column(
        String(64), nullable=True, index=True
    )
    extracted_text: Mapped[str] = mapped_column(Text, nullable=False, default="")
    pages_json: Mapped[list[dict]] = mapped_column(JSON, nullable=False, default=list)
    page_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    extracted_skills: Mapped[list[dict]] = mapped_column(
        JSON, nullable=False, default=list
    )
    processing_status: Mapped[str] = mapped_column(
        String(32), nullable=False, default="ready"
    )
    session_id: Mapped[str | None] = mapped_column(
        String(64), nullable=True, index=True
    )
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_utc_now, index=True
    )

    analyses: Mapped[list["MatchingAnalysis"]] = relationship(
        back_populates="resume",
        cascade="all, delete-orphan",
        passive_deletes=True,
    )
    improvement_reports: Mapped[list["ResumeImprovementReport"]] = relationship(
        back_populates="resume",
        cascade="all, delete-orphan",
        passive_deletes=True,
    )


class JobDescription(Base):
    """Persisted job description and extracted required skills."""

    __tablename__ = "job_descriptions"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    title: Mapped[str] = mapped_column(String(200), nullable=False, index=True)
    company: Mapped[str | None] = mapped_column(String(200), nullable=True)
    description_text: Mapped[str] = mapped_column(Text, nullable=False)
    extracted_skills: Mapped[list[dict]] = mapped_column(
        JSON, nullable=False, default=list
    )
    session_id: Mapped[str | None] = mapped_column(
        String(64), nullable=True, index=True
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_utc_now, index=True
    )

    analyses: Mapped[list["MatchingAnalysis"]] = relationship(
        back_populates="job",
        cascade="all, delete-orphan",
        passive_deletes=True,
    )


class MatchingAnalysis(Base):
    """Persisted resume-to-job matching analysis and scores."""

    __tablename__ = "matching_analyses"
    __table_args__ = (
        Index("ix_matching_analyses_resume_job", "resume_id", "job_id"),
    )

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    resume_id: Mapped[str] = mapped_column(
        String(64),
        ForeignKey("resumes.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    job_id: Mapped[str] = mapped_column(
        String(64),
        ForeignKey("job_descriptions.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    tfidf_score: Mapped[float] = mapped_column(Float, nullable=False)
    semantic_score: Mapped[float | None] = mapped_column(Float, nullable=True)
    combined_score: Mapped[float] = mapped_column(Float, nullable=False, index=True)
    scoring_method: Mapped[str] = mapped_column(
        String(32), nullable=False, index=True
    )
    semantic_available: Mapped[bool] = mapped_column(Boolean, nullable=False)
    fallback_warning: Mapped[str | None] = mapped_column(Text, nullable=True)
    matching_skills: Mapped[list[str]] = mapped_column(
        JSON, nullable=False, default=list
    )
    missing_skills: Mapped[list[str]] = mapped_column(
        JSON, nullable=False, default=list
    )
    additional_skills: Mapped[list[str]] = mapped_column(
        JSON, nullable=False, default=list
    )
    partial_matches: Mapped[list[dict]] = mapped_column(
        JSON, nullable=False, default=list
    )
    categorized_skills: Mapped[dict] = mapped_column(
        JSON, nullable=False, default=dict
    )
    recommendations: Mapped[list[str]] = mapped_column(
        JSON, nullable=False, default=list
    )
    score_explanation: Mapped[str] = mapped_column(Text, nullable=False)
    session_id: Mapped[str | None] = mapped_column(
        String(64), nullable=True, index=True
    )
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="completed")
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_utc_now, index=True
    )

    resume: Mapped["Resume"] = relationship(back_populates="analyses")
    job: Mapped["JobDescription"] = relationship(back_populates="analyses")
    skill_gaps: Mapped[list["SkillGapItem"]] = relationship(
        back_populates="analysis",
        cascade="all, delete-orphan",
        passive_deletes=True,
    )
    improvement_reports: Mapped[list["ResumeImprovementReport"]] = relationship(
        back_populates="analysis",
        cascade="all, delete-orphan",
        passive_deletes=True,
    )


class SkillGapItem(Base):
    """Persisted missing-skill gap, priority, and learning suggestion."""

    __tablename__ = "skill_gaps"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    analysis_id: Mapped[str] = mapped_column(
        String(64),
        ForeignKey("matching_analyses.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    missing_skill: Mapped[str] = mapped_column(String(120), nullable=False)
    skill_category: Mapped[str] = mapped_column(String(80), nullable=False)
    priority: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    priority_reason: Mapped[str] = mapped_column(Text, nullable=False)
    why_it_matters: Mapped[str] = mapped_column(Text, nullable=False)
    learning_recommendation: Mapped[str] = mapped_column(Text, nullable=False)
    suggested_project: Mapped[str] = mapped_column(Text, nullable=False)

    analysis: Mapped["MatchingAnalysis"] = relationship(back_populates="skill_gaps")


class ResumeImprovementReport(Base):
    """Persisted resume quality score, bullet rewrites, and learning roadmap."""

    __tablename__ = "resume_improvement_reports"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    resume_id: Mapped[str] = mapped_column(
        String(64),
        ForeignKey("resumes.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    analysis_id: Mapped[str | None] = mapped_column(
        String(64),
        ForeignKey("matching_analyses.id", ondelete="CASCADE"),
        nullable=True,
        index=True,
    )
    job_id: Mapped[str | None] = mapped_column(
        String(64),
        ForeignKey("job_descriptions.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    overall_quality_score: Mapped[float] = mapped_column(Float, nullable=False)
    score_breakdown: Mapped[list[dict]] = mapped_column(
        JSON, nullable=False, default=list
    )
    strengths: Mapped[list[str]] = mapped_column(JSON, nullable=False, default=list)
    weaknesses: Mapped[list[str]] = mapped_column(JSON, nullable=False, default=list)
    recommendations: Mapped[list[dict]] = mapped_column(
        JSON, nullable=False, default=list
    )
    bullet_improvements: Mapped[list[dict]] = mapped_column(
        JSON, nullable=False, default=list
    )
    learning_roadmap: Mapped[list[dict]] = mapped_column(
        JSON, nullable=False, default=list
    )
    scoring_methodology: Mapped[str] = mapped_column(Text, nullable=False)
    scoring_method: Mapped[str] = mapped_column(String(32), nullable=False)
    session_id: Mapped[str | None] = mapped_column(
        String(64), nullable=True, index=True
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_utc_now, index=True
    )

    resume: Mapped["Resume"] = relationship(back_populates="improvement_reports")
    analysis: Mapped["MatchingAnalysis | None"] = relationship(
        back_populates="improvement_reports"
    )


class DemoSession(Base):
    """Server-issued anonymous session record with explicit expiration."""

    __tablename__ = "demo_sessions"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_utc_now
    )
    last_seen_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_utc_now
    )
    expires_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, index=True
    )


class RateLimitBucket(Base):
    """Database-backed sliding-minute rate limit counter for serverless instances."""

    __tablename__ = "rate_limit_buckets"

    key: Mapped[str] = mapped_column(String(128), primary_key=True)
    window_start: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, index=True
    )
    count: Mapped[int] = mapped_column(Integer, nullable=False, default=1)


class PendingUpload(Base):
    """Tracks issued signed upload URLs so abandoned uploads can be cleaned up."""

    __tablename__ = "pending_uploads"

    document_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    session_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_utc_now
    )
    expires_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, index=True
    )


class PendingStorageDeletion(Base):
    """Retryable queue for private storage objects whose deletion previously failed."""

    __tablename__ = "pending_storage_deletions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    session_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    document_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    kind: Mapped[str] = mapped_column(String(32), nullable=False, default="resume")
    attempts: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    last_error: Mapped[str | None] = mapped_column(String(200), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_utc_now
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_utc_now, index=True
    )
