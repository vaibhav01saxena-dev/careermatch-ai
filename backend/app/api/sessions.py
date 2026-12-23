"""API routes for anonymous public session lifecycle and immediate data deletion."""

import hmac
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from pydantic import BaseModel
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from backend.app.core.config import Settings, get_settings
from backend.app.core.demo import (
    cleanup_expired_demo_records,
    create_demo_session,
    delete_session_data,
    resolve_demo_session,
)
from backend.app.db.models import DemoSession, MatchingAnalysis, Resume
from backend.app.db.session import get_db

router = APIRouter(prefix="/api/v1/sessions", tags=["Sessions"])


class SessionStatusResponse(BaseModel):
    """Public metadata for an anonymous visitor session (never exposes raw secret)."""

    active: bool
    demo_mode: bool
    ttl_minutes: int
    expires_at: datetime | None = None
    resume_count: int = 0
    analysis_count: int = 0


class SessionDeleteResponse(BaseModel):
    """Summary of immediately purged session data."""

    status: str
    deleted_resumes: int
    deleted_jobs: int
    deleted_analyses: int
    deleted_reports: int


@router.post(
    "",
    response_model=SessionStatusResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_public_session(
    request: Request,
    response: Response,
    settings: Settings = Depends(get_settings),
    db: Session = Depends(get_db),
) -> SessionStatusResponse:
    """Issue a new server-signed anonymous visitor session in public mode."""
    if not settings.demo_mode:
        return SessionStatusResponse(
            active=True,
            demo_mode=False,
            ttl_minutes=0,
            expires_at=None,
        )

    _, _, expires_at = create_demo_session(request, response, settings, db)
    return SessionStatusResponse(
        active=True,
        demo_mode=True,
        ttl_minutes=settings.demo_session_ttl_minutes,
        expires_at=expires_at,
        resume_count=0,
        analysis_count=0,
    )


@router.get(
    "/current",
    response_model=SessionStatusResponse,
    status_code=status.HTTP_200_OK,
)
def get_current_session(
    request: Request,
    response: Response,
    settings: Settings = Depends(get_settings),
    db: Session = Depends(get_db),
) -> SessionStatusResponse:
    """Return status and resource counts for the current anonymous session."""
    if not settings.demo_mode:
        return SessionStatusResponse(
            active=True,
            demo_mode=False,
            ttl_minutes=0,
            expires_at=None,
        )

    session_id = resolve_demo_session(request, response, settings, db, allow_auto_create=False)
    row = db.get(DemoSession, session_id) if session_id else None
    resume_count = int(
        db.scalar(
            select(func.count()).select_from(Resume).where(Resume.session_id == session_id)
        )
        or 0
    )
    analysis_count = int(
        db.scalar(
            select(func.count())
            .select_from(MatchingAnalysis)
            .where(MatchingAnalysis.session_id == session_id)
        )
        or 0
    )
    expires_at = row.expires_at if row is not None else datetime.now(timezone.utc)
    return SessionStatusResponse(
        active=True,
        demo_mode=True,
        ttl_minutes=settings.demo_session_ttl_minutes,
        expires_at=expires_at,
        resume_count=resume_count,
        analysis_count=analysis_count,
    )


@router.delete(
    "/current",
    response_model=SessionDeleteResponse,
    status_code=status.HTTP_200_OK,
)
def delete_current_session(
    request: Request,
    response: Response,
    settings: Settings = Depends(get_settings),
    db: Session = Depends(get_db),
) -> SessionDeleteResponse:
    """Immediately delete all uploaded PDFs and database records for the current session."""
    if not settings.demo_mode:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Session deletion is only applicable in public mode.",
        )

    session_id = resolve_demo_session(request, response, settings, db, allow_auto_create=False)
    assert session_id is not None
    counts = delete_session_data(session_id=session_id, settings=settings, db=db)
    if "X-Demo-Session" in response.headers:
        del response.headers["X-Demo-Session"]
    return SessionDeleteResponse(status="deleted", **counts)


@router.get(
    "/cleanup",
    status_code=status.HTTP_200_OK,
)
def run_scheduled_cleanup(
    request: Request,
    settings: Settings = Depends(get_settings),
    db: Session = Depends(get_db),
) -> dict[str, int | str]:
    """Scheduled cleanup endpoint for Supabase pg_cron / Vercel Cron."""
    if settings.is_serverless and not settings.cron_secret:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="CRON_SECRET must be configured for scheduled cleanup.",
        )
    if settings.cron_secret:
        auth_header = request.headers.get("Authorization", "")
        expected = f"Bearer {settings.cron_secret}"
        if not hmac.compare_digest(auth_header, expected):
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid cron authorization.",
            )
    stats = cleanup_expired_demo_records(db, settings)
    return {"status": "cleaned", **stats}
