"""API routes for resume PDF upload, skill extraction, and resume library."""

from datetime import datetime, timedelta, timezone
import uuid

from fastapi import APIRouter, Depends, File, HTTPException, Query, Request, Response, UploadFile, status
from fastapi.concurrency import run_in_threadpool
from pydantic import BaseModel
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from backend.app.core.config import Settings, get_settings
from backend.app.core.demo import (
    DEMO_SEED_SESSION_ID,
    demo_rate_limiter,
    resolve_demo_session,
    upload_rate_limiter,
)
from backend.app.db.models import PendingUpload, Resume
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
from backend.app.services.supabase_storage import (
    create_signed_upload_url,
    delete_private_object,
    download_private_object,
    is_supabase_storage_configured,
)

router = APIRouter(prefix="/api/v1/resumes", tags=["Resumes"])


class SignedUploadUrlRequest(BaseModel):
    filename: str
    file_size_bytes: int


class SignedUploadUrlResponse(BaseModel):
    storage_enabled: bool
    document_id: str | None = None
    signed_url: str | None = None


class IngestStorageRequest(BaseModel):
    document_id: str
    filename: str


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
        if settings.is_serverless and not is_supabase_storage_configured(settings):
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="Private Supabase Storage is required in serverless production.",
            )
        demo_rate_limiter.check(session_id, settings.demo_rate_limit_per_minute, db=db)
        upload_rate_limiter.check(
            f"sess:{session_id}", settings.public_upload_rate_limit_per_minute, db=db
        )
        upload_rate_limiter.check(
            "global:upload", settings.public_global_upload_rate_limit_per_minute, db=db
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


@router.post(
    "/upload-url",
    response_model=SignedUploadUrlResponse,
    status_code=status.HTTP_200_OK,
)
def request_signed_upload_url(
    payload: SignedUploadUrlRequest,
    request: Request,
    response: Response,
    settings: Settings = Depends(get_settings),
    db: Session = Depends(get_db),
) -> SignedUploadUrlResponse:
    """Issue a signed private Supabase Storage upload URL (bypasses 4.5 MB Vercel body cap)."""
    session_id = resolve_demo_session(
        request, response, settings, db, allow_auto_create=False
    )
    if session_id is None:
        return SignedUploadUrlResponse(storage_enabled=False)
    if not is_supabase_storage_configured(settings):
        if settings.is_serverless:
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="Private Supabase Storage is required in serverless production.",
            )
        return SignedUploadUrlResponse(storage_enabled=False)

    if not payload.filename.lower().endswith(".pdf"):
        raise HTTPException(status_code=400, detail="Only PDF (.pdf) files are allowed.")
    if payload.file_size_bytes <= 0 or payload.file_size_bytes > settings.public_max_file_size_bytes:
        raise HTTPException(
            status_code=413,
            detail="File exceeds the 5 MB maximum size limit.",
        )

    demo_rate_limiter.check(session_id, settings.demo_rate_limit_per_minute, db=db)
    upload_rate_limiter.check(
        f"sess:{session_id}", settings.public_upload_rate_limit_per_minute, db=db
    )
    session_resume_count = int(
        db.scalar(
            select(func.count()).select_from(Resume).where(Resume.session_id == session_id)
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

    document_id = uuid.uuid4().hex
    signed = create_signed_upload_url(session_id, document_id, settings)
    now = datetime.now(timezone.utc)
    db.add(
        PendingUpload(
            document_id=document_id,
            session_id=session_id,
            created_at=now,
            expires_at=now + timedelta(minutes=15),
        )
    )
    db.commit()
    return SignedUploadUrlResponse(
        storage_enabled=True,
        document_id=document_id,
        signed_url=signed["signed_url"],
    )


@router.post(
    "/ingest-storage",
    response_model=ResumeUploadResponse,
    status_code=status.HTTP_200_OK,
)
async def ingest_from_private_storage(
    payload: IngestStorageRequest,
    request: Request,
    response: Response,
    settings: Settings = Depends(get_settings),
    db: Session = Depends(get_db),
) -> ResumeUploadResponse:
    """Download a direct-uploaded PDF from private Supabase Storage, validate, and process."""
    session_id = resolve_demo_session(
        request, response, settings, db, allow_auto_create=False
    )
    if session_id is None or not is_supabase_storage_configured(settings):
        raise HTTPException(status_code=400, detail="Private storage ingestion is not active.")

    pending_row = db.get(PendingUpload, payload.document_id)
    if pending_row is None or pending_row.session_id != session_id:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Pending upload record was not found for this session.",
        )

    demo_rate_limiter.check(session_id, settings.demo_rate_limit_per_minute, db=db)
    upload_rate_limiter.check(
        "global:upload", settings.public_global_upload_rate_limit_per_minute, db=db
    )

    try:
        content = await run_in_threadpool(
            download_private_object,
            session_id,
            payload.document_id,
            settings,
            settings.public_max_file_size_bytes,
        )
    except Exception as exc:
        raise HTTPException(
            status_code=404,
            detail="Uploaded file could not be retrieved from private storage.",
        ) from exc

    try:
        result = await run_in_threadpool(
            ingest_resume_pdf,
            filename=payload.filename,
            content=content,
            settings=settings,
            db=db,
            session_id=session_id,
            max_file_size_bytes=settings.public_max_file_size_bytes,
            max_page_count=settings.public_max_page_count,
            max_extracted_text_chars=settings.public_max_extracted_text_chars,
            document_id=payload.document_id,
            already_stored_in_supabase=True,
        )
        db.delete(pending_row)
        db.commit()
        return result
    except ResumeValidationError as exc:
        delete_private_object(session_id, payload.document_id, settings)
        db.delete(pending_row)
        db.commit()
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
