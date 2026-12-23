"""API routes for job description ingestion and skill analysis."""

from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from sqlalchemy.orm import Session

from backend.app.core.config import Settings, get_settings
from backend.app.core.demo import demo_rate_limiter, resolve_demo_session
from backend.app.db.session import get_db
from backend.app.services.job_service import (
    JobAnalyzeRequest,
    JobAnalyzeResponse,
    analyze_and_store_job,
)
from backend.app.services.pdf_ingestion import ResumeValidationError

router = APIRouter(prefix="/api/v1/jobs", tags=["Jobs"])


@router.post(
    "/analyze",
    response_model=JobAnalyzeResponse,
    status_code=status.HTTP_200_OK,
)
def analyze_job(
    payload: JobAnalyzeRequest,
    request: Request,
    response: Response,
    settings: Settings = Depends(get_settings),
    db: Session = Depends(get_db),
) -> JobAnalyzeResponse:
    """Validate, persist, and extract skills from a job description."""
    session_id = resolve_demo_session(
        request, response, settings, db, allow_auto_create=False
    )
    if session_id is not None:
        demo_rate_limiter.check(session_id, settings.demo_rate_limit_per_minute, db=db)
        if len(payload.description or "") > settings.public_max_job_description_length:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=(
                    f"Job description exceeds the public limit of "
                    f"{settings.public_max_job_description_length} characters."
                ),
            )
    try:
        return analyze_and_store_job(
            payload=payload, settings=settings, db=db, session_id=session_id
        )
    except ResumeValidationError as exc:
        raise HTTPException(
            status_code=exc.status_code,
            detail=exc.message,
        ) from exc
