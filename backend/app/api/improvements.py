"""API routes for the Intelligent Resume Improvement Engine."""

from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from sqlalchemy.orm import Session

from backend.app.api.matching import get_configured_semantic_matcher
from backend.app.core.config import Settings, get_settings
from backend.app.core.demo import (
    demo_rate_limiter,
    inference_rate_limiter,
    resolve_demo_session,
)
from backend.app.db.session import get_db
from backend.app.ml.semantic_matcher import SemanticMatcher
from backend.app.services.improvement_service import (
    ImprovementReportResponse,
    generate_analysis_improvement_report,
    generate_resume_improvement_report,
    get_improvement_report_by_id,
    get_improvement_report_for_analysis,
)
from backend.app.services.pdf_ingestion import ResumeValidationError

router = APIRouter(prefix="/api/v1/improvements", tags=["Improvements"])


@router.post(
    "/resume/{document_id}",
    response_model=ImprovementReportResponse,
    status_code=status.HTTP_200_OK,
)
def improve_resume_standalone(
    document_id: str,
    request: Request,
    response: Response,
    settings: Settings = Depends(get_settings),
    db: Session = Depends(get_db),
) -> ImprovementReportResponse:
    """Analyze standalone resume quality and generate bullet improvements."""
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
    try:
        return generate_resume_improvement_report(
            document_id=document_id,
            settings=settings,
            db=db,
            session_id=session_id,
        )
    except ResumeValidationError as exc:
        raise HTTPException(
            status_code=exc.status_code,
            detail=exc.message,
        ) from exc


@router.post(
    "/analysis/{analysis_id}",
    response_model=ImprovementReportResponse,
    status_code=status.HTTP_200_OK,
)
def improve_resume_for_analysis(
    analysis_id: str,
    request: Request,
    response: Response,
    settings: Settings = Depends(get_settings),
    db: Session = Depends(get_db),
    semantic_matcher: SemanticMatcher = Depends(get_configured_semantic_matcher),
) -> ImprovementReportResponse:
    """Generate job-specific resume improvements, bullet rewrites, and learning roadmap."""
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
    try:
        return generate_analysis_improvement_report(
            analysis_id=analysis_id,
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
    "/analysis/{analysis_id}",
    response_model=ImprovementReportResponse,
    status_code=status.HTTP_200_OK,
)
def get_analysis_improvement(
    analysis_id: str,
    request: Request,
    response: Response,
    settings: Settings = Depends(get_settings),
    db: Session = Depends(get_db),
) -> ImprovementReportResponse:
    """Retrieve the latest saved improvement report for a matching analysis."""
    session_id = resolve_demo_session(
        request, response, settings, db, allow_auto_create=False
    )
    try:
        return get_improvement_report_for_analysis(
            analysis_id=analysis_id, db=db, session_id=session_id
        )
    except ResumeValidationError as exc:
        raise HTTPException(
            status_code=exc.status_code,
            detail=exc.message,
        ) from exc


@router.get(
    "/{report_id}",
    response_model=ImprovementReportResponse,
    status_code=status.HTTP_200_OK,
)
def get_improvement_report(
    report_id: str,
    request: Request,
    response: Response,
    settings: Settings = Depends(get_settings),
    db: Session = Depends(get_db),
) -> ImprovementReportResponse:
    """Retrieve a saved improvement report by report_id."""
    session_id = resolve_demo_session(
        request, response, settings, db, allow_auto_create=False
    )
    try:
        return get_improvement_report_by_id(
            report_id=report_id, db=db, session_id=session_id
        )
    except ResumeValidationError as exc:
        raise HTTPException(
            status_code=exc.status_code,
            detail=exc.message,
        ) from exc
