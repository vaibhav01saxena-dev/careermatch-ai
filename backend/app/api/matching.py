"""API routes for Resume-to-Job Description matching and analysis history."""

from datetime import datetime
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Query, Request, Response, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from backend.app.core.config import Settings, get_settings
from backend.app.core.demo import (
    cleanup_expired_demo_records,
    demo_rate_limiter,
    inference_rate_limiter,
    resolve_demo_session,
)
from backend.app.db.models import MatchingAnalysis
from backend.app.db.session import get_db
from backend.app.ml.semantic_matcher import (
    ModelReadinessStatus,
    SemanticMatcher,
    get_semantic_matcher,
)
from backend.app.services.history_service import (
    AnalysisDetailResponse,
    AnalysisHistoryListResponse,
    DeleteResponse,
    delete_analysis,
    get_analysis_detail,
    list_analysis_history,
)
from backend.app.services.matching_service import (
    MatchAnalyzeRequest,
    MatchAnalyzeResponse,
    analyze_resume_job_match,
)
from backend.app.services.pdf_ingestion import ResumeValidationError
from backend.app.services.skill_gap_service import (
    SkillGapResponse,
    get_skill_gaps_for_analysis,
)

router = APIRouter(prefix="/api/v1/matching", tags=["Matching"])


def get_configured_semantic_matcher(
    settings: Settings = Depends(get_settings),
) -> SemanticMatcher:
    """Dependency returning the cached SemanticMatcher for the configured model."""
    return get_semantic_matcher(
        model_name=settings.embedding_model_name,
        local_model_path=str(settings.embedding_local_path),
        model_cache_dir=str(settings.model_cache_dir),
        device=settings.embedding_device,
        max_concurrent_inference=settings.max_concurrent_inference,
    )


@router.get(
    "/model-status",
    response_model=ModelReadinessStatus,
    status_code=status.HTTP_200_OK,
)
def get_model_readiness(
    semantic_matcher: SemanticMatcher = Depends(get_configured_semantic_matcher),
) -> ModelReadinessStatus:
    """Return semantic embedding model readiness and local cache status."""
    return semantic_matcher.check_readiness()


@router.get(
    "/history",
    response_model=AnalysisHistoryListResponse,
    status_code=status.HTTP_200_OK,
)
def get_matching_history(
    request: Request,
    response: Response,
    search: str | None = Query(default=None),
    scoring_method: str | None = Query(default=None),
    date_from: datetime | None = Query(default=None),
    date_to: datetime | None = Query(default=None),
    sort_by: Literal["created_at", "combined_score"] = Query(default="created_at"),
    sort_order: Literal["asc", "desc"] = Query(default="desc"),
    limit: int = Query(default=20, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    settings: Settings = Depends(get_settings),
    db: Session = Depends(get_db),
) -> AnalysisHistoryListResponse:
    """List persisted matching analyses with search, filters, sorting, and pagination."""
    session_id = resolve_demo_session(
        request, response, settings, db, allow_auto_create=False
    )
    if session_id is not None:
        cleanup_expired_demo_records(db, settings)
    return list_analysis_history(
        db=db,
        search=search,
        scoring_method=scoring_method,
        date_from=date_from,
        date_to=date_to,
        sort_by=sort_by,
        sort_order=sort_order,
        limit=limit,
        offset=offset,
        session_id=session_id,
    )


@router.post(
    "/analyze",
    response_model=MatchAnalyzeResponse,
    status_code=status.HTTP_200_OK,
)
def analyze_match(
    payload: MatchAnalyzeRequest,
    request: Request,
    response: Response,
    settings: Settings = Depends(get_settings),
    db: Session = Depends(get_db),
    semantic_matcher: SemanticMatcher = Depends(get_configured_semantic_matcher),
) -> MatchAnalyzeResponse:
    """Compare an uploaded resume against an analyzed job description and persist."""
    session_id = resolve_demo_session(
        request, response, settings, db, allow_auto_create=False
    )
    if session_id is not None:
        demo_rate_limiter.check(session_id, settings.demo_rate_limit_per_minute, db=db)
        inference_rate_limiter.check(
            f"sess:{session_id}", settings.public_inference_rate_limit_per_minute, db=db
        )
        inference_rate_limiter.check(
            "global:inference", settings.public_global_inference_rate_limit_per_minute, db=db
        )
        cleanup_expired_demo_records(db, settings)
        session_analyses = int(
            db.scalar(
                select(func.count())
                .select_from(MatchingAnalysis)
                .where(MatchingAnalysis.session_id == session_id)
            )
            or 0
        )
        if session_analyses >= settings.public_max_analyses_per_session:
            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail=(
                    f"Session analysis limit ({settings.public_max_analyses_per_session}) reached. "
                    "Clear your session data to run additional analyses."
                ),
            )
    try:
        return analyze_resume_job_match(
            payload=payload,
            settings=settings,
            db=db,
            semantic_matcher=semantic_matcher,
            session_id=session_id,
        )
    except ResumeValidationError as exc:
        raise HTTPException(
            status_code=exc.status_code,
            detail=exc.message,
        ) from exc


@router.get(
    "/{analysis_id}",
    response_model=AnalysisDetailResponse,
    status_code=status.HTTP_200_OK,
)
def get_analysis(
    analysis_id: str,
    request: Request,
    response: Response,
    settings: Settings = Depends(get_settings),
    db: Session = Depends(get_db),
) -> AnalysisDetailResponse:
    """Retrieve a single persisted matching analysis report."""
    session_id = resolve_demo_session(
        request, response, settings, db, allow_auto_create=False
    )
    try:
        return get_analysis_detail(
            analysis_id=analysis_id, db=db, session_id=session_id
        )
    except ResumeValidationError as exc:
        raise HTTPException(
            status_code=exc.status_code,
            detail=exc.message,
        ) from exc


@router.delete(
    "/{analysis_id}",
    response_model=DeleteResponse,
    status_code=status.HTTP_200_OK,
)
def remove_analysis(
    analysis_id: str,
    request: Request,
    response: Response,
    settings: Settings = Depends(get_settings),
    db: Session = Depends(get_db),
) -> DeleteResponse:
    """Delete a persisted matching analysis and its skill gaps."""
    session_id = resolve_demo_session(
        request, response, settings, db, allow_auto_create=False
    )
    try:
        return delete_analysis(analysis_id=analysis_id, db=db, session_id=session_id)
    except ResumeValidationError as exc:
        raise HTTPException(
            status_code=exc.status_code,
            detail=exc.message,
        ) from exc


@router.get(
    "/{analysis_id}/skill-gaps",
    response_model=SkillGapResponse,
    status_code=status.HTTP_200_OK,
)
def get_analysis_skill_gaps(
    analysis_id: str,
    request: Request,
    response: Response,
    settings: Settings = Depends(get_settings),
    db: Session = Depends(get_db),
) -> SkillGapResponse:
    """Return persisted skill gap analysis, priorities, and learning recommendations."""
    session_id = resolve_demo_session(
        request, response, settings, db, allow_auto_create=False
    )
    try:
        return get_skill_gaps_for_analysis(
            analysis_id=analysis_id,
            db=db,
            session_id=session_id,
        )
    except ResumeValidationError as exc:
        raise HTTPException(
            status_code=exc.status_code,
            detail=exc.message,
        ) from exc
