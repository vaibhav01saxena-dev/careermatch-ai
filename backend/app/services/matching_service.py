"""Service layer for Resume-to-Job Description matching and DB persistence."""

import logging
import uuid

from pydantic import BaseModel
from sqlalchemy.orm import Session

from backend.app.core.config import Settings
from backend.app.db.models import MatchingAnalysis, Resume, SkillGapItem
from backend.app.ml.matching_engine import combine_scores
from backend.app.ml.semantic_matcher import (
    SemanticMatcher,
    SemanticModelLoadError,
    get_semantic_matcher,
)
from backend.app.ml.skill_extractor import ExtractedSkill, SkillExtractor
from backend.app.ml.skill_gap_analyzer import (
    analyze_skill_gaps,
    map_skill_to_gap_category,
)
from backend.app.ml.tfidf_matcher import compute_tfidf_similarity
from backend.app.services.job_service import get_job_record
from backend.app.services.pdf_ingestion import ResumeValidationError
from backend.app.services.skill_service import get_skill_extractor

logger = logging.getLogger(__name__)


class MatchAnalyzeRequest(BaseModel):
    """Input payload for POST /api/v1/matching/analyze."""

    document_id: str
    job_id: str


class MatchAnalyzeResponse(BaseModel):
    """Structured matching analysis response."""

    analysis_id: str
    document_id: str
    job_id: str
    tfidf_score: float
    semantic_score: float | None
    combined_score: float
    scoring_method: str
    semantic_available: bool
    fallback_warning: str | None = None
    matching_skills: list[str]
    missing_skills: list[str]
    score_explanation: str
    status: str


def analyze_resume_job_match(
    payload: MatchAnalyzeRequest,
    settings: Settings,
    db: Session,
    semantic_matcher: SemanticMatcher | None = None,
    skill_extractor: SkillExtractor | None = None,
    session_id: str | None = None,
) -> MatchAnalyzeResponse:
    """Compute TF-IDF, semantic/fallback, combined, and skill-gap match results and persist."""
    doc_id = payload.document_id.strip()
    job_id = payload.job_id.strip()
    if not doc_id or not job_id:
        raise ResumeValidationError(
            "Both document_id and job_id must be provided.",
            status_code=400,
        )

    # 1. Load persisted resume from DB.
    resume_row = db.get(Resume, doc_id)
    if resume_row is None or (
        session_id is not None and resume_row.session_id not in (session_id, "demo_seed")
    ):
        raise ResumeValidationError(
            f"Resume document '{doc_id}' was not found.",
            status_code=404,
        )

    # 2. Load persisted job description from DB.
    job_record = get_job_record(job_id, db, session_id=session_id)

    # 3. Reuse extracted resume skills or extract from stored pages.
    extractor = skill_extractor or get_skill_extractor()
    if resume_row.extracted_skills:
        resume_skills = [
            ExtractedSkill.model_validate(item)
            for item in resume_row.extracted_skills
        ]
    else:
        page_inputs = [
            (int(p["page_number"]), str(p["text"]))
            for p in (resume_row.pages_json or [])
        ]
        resume_skills = extractor.extract_from_pages(page_inputs)

    resume_text = resume_row.extracted_text or ""

    # 4. Compute TF-IDF lexical similarity.
    tfidf_score = compute_tfidf_similarity(resume_text, job_record.description)

    # 5. Compute semantic similarity using cached model, or fall back to lexical-only TF-IDF.
    matcher = semantic_matcher or get_semantic_matcher(
        model_name=settings.embedding_model_name,
        local_model_path=str(settings.embedding_local_path),
        model_cache_dir=str(settings.model_cache_dir),
        device=settings.embedding_device,
        max_concurrent_inference=settings.max_concurrent_inference,
    )
    semantic_score: float | None = None
    semantic_available = True
    scoring_method = "hybrid"
    fallback_warning: str | None = None

    try:
        semantic_score = matcher.compute_similarity(resume_text, job_record.description)
        combined_score = combine_scores(
            tfidf_score=tfidf_score,
            semantic_score=semantic_score,
            tfidf_weight=settings.tfidf_weight,
            semantic_weight=settings.semantic_weight,
        )
        explanation = (
            "Scores (0-100) measure lexical keyword overlap (TF-IDF) and "
            "conceptual text similarity (embeddings); they do not predict hiring outcomes."
        )
        if getattr(matcher, "last_chunk_truncated", False):
            explanation += (
                " Note: input exceeded the 24-chunk semantic evaluation limit; "
                "passages beyond 24 chunks were not included in the semantic score."
            )
    except SemanticModelLoadError:
        logger.warning(
            "Semantic model unavailable during match analysis; using TF-IDF lexical-only fallback."
        )
        semantic_available = False
        scoring_method = "lexical_only"
        combined_score = tfidf_score
        fallback_warning = (
            "Semantic embedding model is unavailable. Matching was performed using "
            "TF-IDF lexical-only scoring."
        )
        explanation = (
            "Lexical-only score (0-100) measures keyword and keyphrase overlap (TF-IDF) "
            "because the semantic model was unavailable; it does not predict hiring outcomes."
        )

    # 6. Compute skill gap analysis & recommendations.
    gap_report = analyze_skill_gaps(
        resume_skills=resume_skills,
        job_skills=job_record.extracted_skills,
        job_description=job_record.description,
        job_title=job_record.title,
    )

    analysis_id = uuid.uuid4().hex
    analysis_row = MatchingAnalysis(
        id=analysis_id,
        resume_id=doc_id,
        job_id=job_id,
        tfidf_score=tfidf_score,
        semantic_score=semantic_score,
        combined_score=combined_score,
        scoring_method=scoring_method,
        semantic_available=semantic_available,
        fallback_warning=fallback_warning,
        matching_skills=gap_report.matching_skills,
        missing_skills=gap_report.missing_skills,
        additional_skills=gap_report.additional_skills,
        partial_matches=[pm.model_dump() for pm in gap_report.partial_matches],
        categorized_skills=gap_report.categorized_skills,
        recommendations=gap_report.recommendations,
        score_explanation=explanation,
        session_id=session_id,
        status="completed",
    )

    priority_by_skill = {d.skill: d for d in gap_report.priority_details}
    gap_rows: list[SkillGapItem] = []
    for suggestion in gap_report.learning_suggestions:
        detail = priority_by_skill[suggestion.skill]
        gap_rows.append(
            SkillGapItem(
                analysis_id=analysis_id,
                missing_skill=suggestion.skill,
                skill_category=map_skill_to_gap_category(suggestion.skill),
                priority=suggestion.priority.value,
                priority_reason=detail.reason,
                why_it_matters=suggestion.why_it_matters,
                learning_recommendation=suggestion.suggested_topic,
                suggested_project=suggestion.suggested_project,
            )
        )

    try:
        db.add(analysis_row)
        db.add_all(gap_rows)
        db.commit()
    except Exception:
        db.rollback()
        raise

    return MatchAnalyzeResponse(
        analysis_id=analysis_id,
        document_id=doc_id,
        job_id=job_id,
        tfidf_score=tfidf_score,
        semantic_score=semantic_score,
        combined_score=combined_score,
        scoring_method=scoring_method,
        semantic_available=semantic_available,
        fallback_warning=fallback_warning,
        matching_skills=gap_report.matching_skills,
        missing_skills=gap_report.missing_skills,
        score_explanation=explanation,
        session_id=session_id,
        status="completed",
    )
