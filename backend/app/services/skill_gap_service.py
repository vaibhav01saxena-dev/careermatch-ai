"""Service layer for reading persisted Skill Gap Analysis reports."""

from collections import defaultdict

from pydantic import BaseModel
from sqlalchemy.orm import Session

from backend.app.db.models import MatchingAnalysis
from backend.app.ml.skill_gap_analyzer import (
    LearningSuggestion,
    MissingSkillPriority,
    PartialSkillMatch,
    SkillPriority,
)
from backend.app.services.pdf_ingestion import ResumeValidationError


class SkillGapResponse(BaseModel):
    """Structured API response for GET /api/v1/matching/{analysis_id}/skill-gaps."""

    analysis_id: str
    document_id: str
    job_id: str
    matching_skills: list[str]
    missing_skills: list[str]
    partial_matches: list[PartialSkillMatch]
    additional_skills: list[str]
    categorized_skills: dict[str, dict[str, list[str]]]
    priority_classification: dict[str, list[str]]
    priority_details: list[MissingSkillPriority]
    learning_suggestions: list[LearningSuggestion]
    recommendations: list[str]
    status: str


def get_skill_gaps_for_analysis(
    analysis_id: str,
    db: Session,
    session_id: str | None = None,
) -> SkillGapResponse:
    """Load persisted matching analysis and skill gaps from SQLite."""
    analysis = db.get(MatchingAnalysis, analysis_id)
    if analysis is None or (session_id is not None and analysis.session_id != session_id):
        raise ResumeValidationError(
            f"Matching analysis '{analysis_id}' was not found.",
            status_code=404,
        )

    priority_classification: dict[str, list[str]] = {
        SkillPriority.HIGH.value: [],
        SkillPriority.MEDIUM.value: [],
        SkillPriority.LOW.value: [],
    }
    priority_details: list[MissingSkillPriority] = []
    learning_suggestions: list[LearningSuggestion] = []

    for item in analysis.skill_gaps:
        priority_enum = SkillPriority(item.priority)
        priority_classification[priority_enum.value].append(item.missing_skill)
        priority_details.append(
            MissingSkillPriority(
                skill=item.missing_skill,
                priority=priority_enum,
                reason=item.priority_reason,
            )
        )
        learning_suggestions.append(
            LearningSuggestion(
                skill=item.missing_skill,
                priority=priority_enum,
                why_it_matters=item.why_it_matters,
                suggested_topic=item.learning_recommendation,
                suggested_project=item.suggested_project,
            )
        )

    return SkillGapResponse(
        analysis_id=analysis.id,
        document_id=analysis.resume_id,
        job_id=analysis.job_id,
        matching_skills=list(analysis.matching_skills or []),
        missing_skills=list(analysis.missing_skills or []),
        partial_matches=[
            PartialSkillMatch.model_validate(pm)
            for pm in (analysis.partial_matches or [])
        ],
        additional_skills=list(analysis.additional_skills or []),
        categorized_skills=dict(analysis.categorized_skills or defaultdict(dict)),
        priority_classification=priority_classification,
        priority_details=priority_details,
        learning_suggestions=learning_suggestions,
        recommendations=list(analysis.recommendations or []),
        status=analysis.status,
    )
