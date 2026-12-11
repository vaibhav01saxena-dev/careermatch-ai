"""API routes for resume PDF upload, skill extraction, and resume library."""

from fastapi import APIRouter, Depends, File, HTTPException, Query, Request, Response, UploadFile, status
from fastapi.concurrency import run_in_threadpool
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from backend.app.core.config import Settings, get_settings
from backend.app.core.demo import (
    DEMO_SEED_SESSION_ID,
    demo_rate_limiter,
    resolve_demo_session,
    upload_rate_limiter,
)
from backend.app.db.models import Resume
from backend.app.db.session import get_db
from backend.app.services.history_service import (
    DeleteResponse,
    OrphanedStorageReport,
    ResumeDetailResponse,
    ResumeListResponse,
    delete_resume,
    get_resume_detail,
    inspect_orphaned_storage,
    list_resumes,
)
from backend.app.services.pdf_ingestion import (
    ResumeUploadResponse,
    ResumeValidationError,
    ingest_resume_pdf,
)
from backend.app.services.skill_service import (
    SkillExtractionResponse,
    extract_skills_for_document,
)

router = APIRouter(prefix="/api/v1/resumes", tags=["Resumes"])


@router.get(
    "",
    response_model=ResumeListResponse,
    status_code=status.HTTP_200_OK,
)
def get_resumes(
    request: Request,
    response: Response,
    search: str | None = Query(default=None),
    limit: int = Query(default=20, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    settings: Settings = Depends(get_settings),
    db: Session = Depends(get_db),
) -> ResumeListResponse:
    """List uploaded resumes with pagination and optional filename search."""
    session_id = resolve_demo_session(
        request, response, settings, db, allow_auto_create=True
    )
    return list_resumes(
        db=db,
        search=search,
        limit=limit,
        offset=offset,
        session_ids=[session_id, DEMO_SEED_SESSION_ID] if session_id is not None else None,
    )


@router.post(
    "/upload",
    response_model=ResumeUploadResponse,
    status_code=status.HTTP_200_OK,
)
async def upload_resume_pdf(
    request: Request,
    response: Response,
    file: UploadFile = File(...),
    settings: Settings = Depends(get_settings),
    db: Session = Depends(get_db),
) -> ResumeUploadResponse:
    """Upload a resume PDF, validate and store it safely, extract text/skills, and persist."""
    session_id = resolve_demo_session(
        request, response, settings, db, allow_auto_create=False
    )
    max_file_bytes = settings.max_file_size_bytes
    max_pages = settings.max_page_count
    max_chars = settings.max_extracted_text_chars

    if session_id is not None:
        demo_rate_limiter.check(session_id, settings.demo_rate_limit_per_minute)
        upload_rate_limiter.check(
            f"sess:{session_id}", settings.public_upload_rate_limit_per_minute
        )
        upload_rate_limiter.check(
            "global:upload", settings.public_global_upload_rate_limit_per_minute
        )

        session_resume_count = int(
            db.scalar(
                select(func.count())
                .select_from(Resume)
                .where(Resume.session_id == session_id)
            )
            or 0
        )
        if session_resume_count >= settings.public_max_resumes_per_session:
            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail=(
                    f"Session resume limit ({settings.public_max_resumes_per_session}) reached. "
                    "Delete an existing resume or clear your session to upload another."
                ),
            )

        if settings.upload_dir.exists():
            total_upload_bytes = sum(
                p.stat().st_size for p in settings.upload_dir.glob("*.pdf") if p.is_file()
            )
            if total_upload_bytes >= settings.public_max_global_upload_bytes:
                raise HTTPException(
                    status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                    detail="Temporary public storage capacity is currently full. Please try again shortly.",
                )

        max_file_bytes = settings.public_max_file_size_bytes
        max_pages = settings.public_max_page_count
        max_chars = settings.public_max_extracted_text_chars

    content = await file.read(max_file_bytes + 1)

    try:
        return await run_in_threadpool(
            ingest_resume_pdf,
            filename=file.filename,
            content=content,
            settings=settings,
            db=db,
            session_id=session_id,
            max_file_size_bytes=max_file_bytes,
            max_page_count=max_pages,
            max_extracted_text_chars=max_chars,
        )
    except ResumeValidationError as exc:
        raise HTTPException(
            status_code=exc.status_code,
            detail=exc.message,
        ) from exc


@router.get(
    "/diagnostics/orphans",
    response_model=OrphanedStorageReport,
    status_code=status.HTTP_200_OK,
)
def get_orphaned_storage_report(
    settings: Settings = Depends(get_settings),
    db: Session = Depends(get_db),
) -> OrphanedStorageReport:
    """Read-only inspection of orphaned uploaded PDFs and unreferenced jobs."""
    if settings.demo_mode:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Storage diagnostics are disabled in public demo mode.",
        )
    return inspect_orphaned_storage(settings=settings, db=db)


@router.get(
    "/{document_id}",
    response_model=ResumeDetailResponse,
    status_code=status.HTTP_200_OK,
)
def get_resume(
    document_id: str,
    request: Request,
    response: Response,
    settings: Settings = Depends(get_settings),
    db: Session = Depends(get_db),
) -> ResumeDetailResponse:
    """Retrieve a single persisted resume by document_id."""
    session_id = resolve_demo_session(
        request, response, settings, db, allow_auto_create=False
    )
    try:
        return get_resume_detail(
            document_id=document_id,
            db=db,
            allowed_session_ids={session_id, DEMO_SEED_SESSION_ID}
            if session_id is not None
            else None,
        )
    except ResumeValidationError as exc:
        raise HTTPException(
            status_code=exc.status_code,
            detail=exc.message,
        ) from exc


@router.delete(
    "/{document_id}",
    response_model=DeleteResponse,
    status_code=status.HTTP_200_OK,
)
def remove_resume(
    document_id: str,
    request: Request,
    response: Response,
    settings: Settings = Depends(get_settings),
    db: Session = Depends(get_db),
) -> DeleteResponse:
    """Delete a resume, its stored PDF file, and cascaded analyses."""
    session_id = resolve_demo_session(
        request, response, settings, db, allow_auto_create=False
    )
    try:
        return delete_resume(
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
    "/{document_id}/extract-skills",
    response_model=SkillExtractionResponse,
    status_code=status.HTTP_200_OK,
)
def extract_resume_skills(
    document_id: str,
    request: Request,
    response: Response,
    settings: Settings = Depends(get_settings),
    db: Session = Depends(get_db),
) -> SkillExtractionResponse:
    """Extract and categorize skills from a persisted resume PDF."""
    session_id = resolve_demo_session(
        request, response, settings, db, allow_auto_create=False
    )
    try:
        if session_id is not None:
            get_resume_detail(
                document_id=document_id,
                db=db,
                allowed_session_ids={session_id, DEMO_SEED_SESSION_ID},
            )
        return extract_skills_for_document(
            document_id=document_id,
            settings=settings,
            db=db,
        )
    except ResumeValidationError as exc:
        raise HTTPException(
            status_code=exc.status_code,
            detail=exc.message,
        ) from exc
