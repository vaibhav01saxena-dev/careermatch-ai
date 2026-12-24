"""Service layer for generating and persisting Resume Improvement Reports."""

import uuid
from datetime import datetime

from pydantic import BaseModel
from sqlalchemy import desc, select
from sqlalchemy.orm import Session

from backend.app.core.config import Settings
from backend.app.db.models import (
    JobDescription,
    MatchingAnalysis,
    Resume,
    ResumeImprovementReport,
)
from backend.app.ml.resume_improver import (
    BulletImprovement,
    ImprovementRecommendation,
    LearningRoadmapItem,
    ScoreDimension,
    analyze_and_improve_resume,
)
from backend.app.ml.semantic_matcher import SemanticMatcher, get_semantic_matcher
from backend.app.ml.skill_extractor import ExtractedSkill
from backend.app.ml.skill_gap_analyzer import analyze_skill_gaps
from backend.app.services.pdf_ingestion import ResumeValidationError


class ImprovementReportResponse(BaseModel):
    """Persisted resume quality & improvement report response."""

    report_id: str
    resume_id: str
    analysis_id: str | None = None
    job_id: str | None = None
    overall_quality_score: float
    score_breakdown: list[ScoreDimension]
    strengths: list[str]
    weaknesses: list[str]
    recommendations: list[ImprovementRecommendation]
    bullet_improvements: list[BulletImprovement]
    learning_roadmap: list[LearningRoadmapItem]
    scoring_methodology: str
    scoring_method: str
    created_at: datetime


def _row_to_response(row: ResumeImprovementReport) -> ImprovementReportResponse:
    return ImprovementReportResponse(
        report_id=row.id,
        resume_id=row.resume_id,
        analysis_id=row.analysis_id,
        job_id=row.job_id,
        overall_quality_score=row.overall_quality_score,
        score_breakdown=[
            ScoreDimension.model_validate(item) for item in (row.score_breakdown or [])
        ],
        strengths=list(row.strengths or []),
        weaknesses=list(row.weaknesses or []),
        recommendations=[
            ImprovementRecommendation.model_validate(item)
            for item in (row.recommendations or [])
        ],
        bullet_improvements=[
            BulletImprovement.model_validate(item)
            for item in (row.bullet_improvements or [])
        ],
        learning_roadmap=[
            LearningRoadmapItem.model_validate(item)
            for item in (row.learning_roadmap or [])
        ],
        scoring_methodology=row.scoring_methodology,
        scoring_method=row.scoring_method,
        created_at=row.created_at,
    )


def _persist_report(
    db: Session,
    resume_id: str,
    analysis_id: str | None,
    job_id: str | None,
    data,
    session_id: str | None = None,
) -> ImprovementReportResponse:
    report_id = uuid.uuid4().hex
    row = ResumeImprovementReport(
        id=report_id,
        resume_id=resume_id,
        analysis_id=analysis_id,
        job_id=job_id,
        overall_quality_score=data.overall_quality_score,
        score_breakdown=[d.model_dump() for d in data.score_breakdown],
        strengths=data.strengths,
        weaknesses=data.weaknesses,
        recommendations=[r.model_dump() for r in data.recommendations],
        bullet_improvements=[b.model_dump() for b in data.bullet_improvements],
        learning_roadmap=[item.model_dump() for item in data.learning_roadmap],
        scoring_methodology=data.scoring_methodology,
        scoring_method=data.scoring_method,
        session_id=session_id,
    )
    try:
        db.add(row)
        db.commit()
        db.refresh(row)
    except Exception:
        db.rollback()
        raise
    return _row_to_response(row)


def generate_resume_improvement_report(
    document_id: str,
    settings: Settings,
    db: Session,
    semantic_matcher: SemanticMatcher | None = None,
    session_id: str | None = None,
) -> ImprovementReportResponse:
    """Generate and persist a standalone resume quality improvement report."""
    resume_row = db.get(Resume, document_id)
    if resume_row is None or (
        session_id is not None and resume_row.session_id not in (session_id, "demo_seed")
    ):
        raise ResumeValidationError(
            f"Resume document '{document_id}' was not found.",
            status_code=404,
        )

    resume_skills = [
        ExtractedSkill.model_validate(item)
        for item in (resume_row.extracted_skills or [])
    ]
    data = analyze_and_improve_resume(
        resume_text=resume_row.extracted_text or "",
        resume_skills=resume_skills,
        settings=settings,
        semantic_matcher=semantic_matcher,
    )
    return _persist_report(
        db=db,
        resume_id=resume_row.id,
        analysis_id=None,
        job_id=None,
        data=data,
        session_id=session_id,
    )


def generate_analysis_improvement_report(
    analysis_id: str,
    settings: Settings,
    db: Session,
    semantic_matcher: SemanticMatcher | None = None,
    session_id: str | None = None,
) -> ImprovementReportResponse:
    """Generate and persist a job-specific improvement report for a MatchingAnalysis."""
    analysis_row = db.get(MatchingAnalysis, analysis_id)
    if analysis_row is None or (
        session_id is not None and analysis_row.session_id != session_id
    ):
        raise ResumeValidationError(
            f"Matching analysis '{analysis_id}' was not found.",
            status_code=404,
        )

    resume_row = db.get(Resume, analysis_row.resume_id)
    job_row = db.get(JobDescription, analysis_row.job_id)
    if resume_row is None or job_row is None:
        raise ResumeValidationError(
            "Associated resume or job description could not be found.",
            status_code=404,
        )

    resume_skills = [
        ExtractedSkill.model_validate(item)
        for item in (resume_row.extracted_skills or [])
    ]
    job_skills = [
        ExtractedSkill.model_validate(item)
        for item in (job_row.extracted_skills or [])
    ]

    gap_report = analyze_skill_gaps(
        resume_skills=resume_skills,
        job_skills=job_skills,
        job_description=job_row.description_text,
        job_title=job_row.title,
    )

    matcher = semantic_matcher or get_semantic_matcher(
        model_name=settings.embedding_model_name,
        local_model_path=str(settings.embedding_local_path),
        model_cache_dir=str(settings.model_cache_dir),
        device=settings.embedding_device,
    )

    data = analyze_and_improve_resume(
        resume_text=resume_row.extracted_text or "",
        resume_skills=resume_skills,
        settings=settings,
        job_description=job_row.description_text,
        job_title=job_row.title,
        gap_report=gap_report,
        semantic_matcher=matcher,
        job_skills=job_skills,
    )
    return _persist_report(
        db=db,
        resume_id=resume_row.id,
        analysis_id=analysis_row.id,
        job_id=job_row.id,
        data=data,
        session_id=session_id,
    )


def get_improvement_report_by_id(
    report_id: str,
    db: Session,
    session_id: str | None = None,
) -> ImprovementReportResponse:
    """Retrieve a saved improvement report by report_id."""
    row = db.get(ResumeImprovementReport, report_id)
    if row is None or (session_id is not None and row.session_id != session_id):
        raise ResumeValidationError(
            f"Improvement report '{report_id}' was not found.",
            status_code=404,
        )
    return _row_to_response(row)


def get_improvement_report_for_analysis(
    analysis_id: str,
    db: Session,
    session_id: str | None = None,
) -> ImprovementReportResponse:
    """Retrieve the latest saved improvement report for a MatchingAnalysis."""
    stmt = select(ResumeImprovementReport).where(
        ResumeImprovementReport.analysis_id == analysis_id
    )
    if session_id is not None:
        stmt = stmt.where(ResumeImprovementReport.session_id == session_id)
    row = db.scalars(
        stmt.order_by(desc(ResumeImprovementReport.created_at)).limit(1)
    ).first()
    if row is None:
        raise ResumeValidationError(
            f"No improvement report found for analysis '{analysis_id}'.",
            status_code=404,
        )
    return _row_to_response(row)
