"""History and resume library management service backed by SQLAlchemy."""

from datetime import datetime
from typing import Literal

from pydantic import BaseModel
from sqlalchemy import asc, desc, func, or_, select
from sqlalchemy.orm import Session

from backend.app.core.config import Settings
from backend.app.db.models import JobDescription, MatchingAnalysis, Resume
from backend.app.ml.skill_extractor import ExtractedSkill
from backend.app.services.pdf_ingestion import (
    ResumeValidationError,
    stage_resume_file_deletion,
)
from backend.app.services.storage import generate_safe_filename
from backend.app.services.supabase_storage import (
    delete_private_object,
    is_supabase_storage_configured,
)


class ResumeSummary(BaseModel):
    """Sanitized resume metadata for listing (no server filesystem paths)."""

    document_id: str
    original_filename: str
    page_count: int
    total_skills: int
    processing_status: str
    is_sample: bool = False
    created_at: datetime


class ResumeDetailResponse(BaseModel):
    """Detailed persisted resume response."""

    document_id: str
    original_filename: str
    page_count: int
    extracted_text: str
    extracted_skills: list[ExtractedSkill]
    processing_status: str
    error_message: str | None = None
    created_at: datetime


class ResumeListResponse(BaseModel):
    """Paginated resume library listing."""

    total: int
    limit: int
    offset: int
    items: list[ResumeSummary]


class DeleteResponse(BaseModel):
    """Deletion confirmation response."""

    status: str
    deleted_id: str


class OrphanedStorageReport(BaseModel):
    """Read-only diagnostic report of orphaned PDF files and unreferenced jobs."""

    orphaned_pdf_files: list[str]
    missing_pdf_records: list[str]
    unreferenced_job_ids: list[str]
    total_orphaned_files: int
    total_unreferenced_jobs: int


class AnalysisHistoryItem(BaseModel):
    """Summary item for persisted matching analysis history."""

    analysis_id: str
    document_id: str
    resume_filename: str
    job_id: str
    job_title: str
    company: str | None = None
    tfidf_score: float
    semantic_score: float | None
    combined_score: float
    scoring_method: str
    semantic_available: bool
    matching_skills_count: int
    missing_skills_count: int
    status: str
    created_at: datetime


class AnalysisHistoryListResponse(BaseModel):
    """Paginated, filterable analysis history response."""

    total: int
    limit: int
    offset: int
    items: list[AnalysisHistoryItem]


class AnalysisDetailResponse(BaseModel):
    """Full persisted matching analysis report."""

    analysis_id: str
    document_id: str
    resume_filename: str
    job_id: str
    job_title: str
    company: str | None = None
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
    created_at: datetime


def list_resumes(
    db: Session,
    search: str | None = None,
    limit: int = 20,
    offset: int = 0,
    session_id: str | None = None,
    session_ids: list[str] | None = None,
) -> ResumeListResponse:
    """Return paginated resumes ordered newest first."""
    base_stmt = select(Resume)
    count_stmt = select(func.count()).select_from(Resume)

    if session_ids is not None:
        base_stmt = base_stmt.where(Resume.session_id.in_(session_ids))
        count_stmt = count_stmt.where(Resume.session_id.in_(session_ids))
    elif session_id is not None:
        base_stmt = base_stmt.where(Resume.session_id == session_id)
        count_stmt = count_stmt.where(Resume.session_id == session_id)

    if search and search.strip():
        term = f"%{search.strip()}%"
        base_stmt = base_stmt.where(Resume.original_filename.ilike(term))
        count_stmt = count_stmt.where(Resume.original_filename.ilike(term))

    total = int(db.scalar(count_stmt) or 0)
    rows = db.scalars(
        base_stmt.order_by(desc(Resume.created_at)).limit(limit).offset(offset)
    ).all()

    items = [
        ResumeSummary(
            document_id=r.id,
            original_filename=r.original_filename,
            page_count=r.page_count,
            total_skills=len(r.extracted_skills or []),
            processing_status=r.processing_status,
            is_sample=(r.session_id == "demo_seed"),
            created_at=r.created_at,
        )
        for r in rows
    ]
    return ResumeListResponse(total=total, limit=limit, offset=offset, items=items)


def get_resume_detail(
    document_id: str,
    db: Session,
    session_id: str | None = None,
    allowed_session_ids: set[str] | None = None,
) -> ResumeDetailResponse:
    """Return a single persisted resume without exposing internal paths."""
    row = db.get(Resume, document_id)
    if row is None:
        raise ResumeValidationError(
            f"Resume document '{document_id}' was not found.",
            status_code=404,
        )
    if allowed_session_ids is not None and row.session_id not in allowed_session_ids:
        raise ResumeValidationError(
            f"Resume document '{document_id}' was not found.",
            status_code=404,
        )
    if allowed_session_ids is None and session_id is not None and row.session_id != session_id:
        raise ResumeValidationError(
            f"Resume document '{document_id}' was not found.",
            status_code=404,
        )

    return ResumeDetailResponse(
        document_id=row.id,
        original_filename=row.original_filename,
        page_count=row.page_count,
        extracted_text=row.extracted_text,
        extracted_skills=[
            ExtractedSkill.model_validate(s) for s in (row.extracted_skills or [])
        ],
        processing_status=row.processing_status,
        error_message=row.error_message,
        created_at=row.created_at,
    )


def _cleanup_unreferenced_jobs(job_ids: set[str], db: Session) -> None:
    """Delete JobDescription rows that are no longer referenced by any MatchingAnalysis."""
    for jid in job_ids:
        remaining = db.execute(
            select(func.count())
            .select_from(MatchingAnalysis)
            .where(MatchingAnalysis.job_id == jid)
        ).scalar_one()
        if remaining == 0:
            job_row = db.get(JobDescription, jid)
            if job_row is not None:
                db.delete(job_row)


def delete_resume(
    document_id: str,
    settings: Settings,
    db: Session,
    session_id: str | None = None,
) -> DeleteResponse:
    """Delete a resume, cascade its analyses/gaps, clean up unreferenced jobs, and remove its PDF atomically."""
    row = db.get(Resume, document_id)
    if row is None:
        raise ResumeValidationError(
            f"Resume document '{document_id}' was not found.",
            status_code=404,
        )
    if session_id is not None:
        if row.session_id == "demo_seed":
            raise ResumeValidationError(
                "Shared sample resumes cannot be deleted.",
                status_code=403,
            )
        if row.session_id != session_id:
            raise ResumeValidationError(
                f"Resume document '{document_id}' was not found.",
                status_code=404,
            )

    candidate_job_ids = {analysis.job_id for analysis in (row.analyses or [])}
    owner_session_id = row.session_id

    try:
        staged = stage_resume_file_deletion(document_id, settings)
    except OSError as exc:
        raise ResumeValidationError(
            "Failed to remove stored PDF file from disk; database record preserved.",
            status_code=500,
        ) from exc

    try:
        db.delete(row)
        db.flush()
        _cleanup_unreferenced_jobs(candidate_job_ids, db)
        db.commit()
    except Exception:
        db.rollback()
        if staged is not None:
            orig_path, staged_path = staged
            if staged_path.exists():
                try:
                    staged_path.replace(orig_path)
                except OSError:
                    pass
        raise

    if staged is not None:
        _, staged_path = staged
        try:
            staged_path.unlink(missing_ok=True)
        except OSError:
            pass

    if owner_session_id and is_supabase_storage_configured(settings):
        delete_private_object(owner_session_id, document_id, settings)

    return DeleteResponse(status="deleted", deleted_id=document_id)


def inspect_orphaned_storage(
    settings: Settings,
    db: Session,
) -> OrphanedStorageReport:
    """Read-only inspection of orphaned upload files and unreferenced job records."""
    resumes = db.execute(select(Resume.id, Resume.stored_filename)).all()
    known_filenames = {
        stored or generate_safe_filename(rid, ".pdf")
        for rid, stored in resumes
    }

    disk_files: set[str] = set()
    if settings.upload_dir.exists():
        disk_files = {
            p.name
            for p in settings.upload_dir.iterdir()
            if p.is_file() and p.suffix.lower() == ".pdf"
        }

    orphaned_files = sorted(disk_files - known_filenames)
    missing_records = sorted(
        rid
        for rid, stored in resumes
        if (stored or generate_safe_filename(rid, ".pdf")) not in disk_files
    )

    referenced_jobs = {
        row[0]
        for row in db.execute(select(MatchingAnalysis.job_id).distinct()).all()
    }
    all_jobs = {row[0] for row in db.execute(select(JobDescription.id)).all()}
    unreferenced_jobs = sorted(all_jobs - referenced_jobs)

    return OrphanedStorageReport(
        orphaned_pdf_files=orphaned_files,
        missing_pdf_records=missing_records,
        unreferenced_job_ids=unreferenced_jobs,
        total_orphaned_files=len(orphaned_files),
        total_unreferenced_jobs=len(unreferenced_jobs),
    )


def list_analysis_history(
    db: Session,
    search: str | None = None,
    scoring_method: str | None = None,
    date_from: datetime | None = None,
    date_to: datetime | None = None,
    sort_by: Literal["created_at", "combined_score"] = "created_at",
    sort_order: Literal["asc", "desc"] = "desc",
    limit: int = 20,
    offset: int = 0,
    session_id: str | None = None,
) -> AnalysisHistoryListResponse:
    """Search, filter, sort, and paginate persisted matching analyses."""
    stmt = (
        select(MatchingAnalysis, Resume.original_filename, JobDescription.title, JobDescription.company)
        .join(Resume, MatchingAnalysis.resume_id == Resume.id)
        .join(JobDescription, MatchingAnalysis.job_id == JobDescription.id)
    )
    count_stmt = (
        select(func.count())
        .select_from(MatchingAnalysis)
        .join(Resume, MatchingAnalysis.resume_id == Resume.id)
        .join(JobDescription, MatchingAnalysis.job_id == JobDescription.id)
    )

    filters = []
    if session_id is not None:
        filters.append(MatchingAnalysis.session_id == session_id)
    if search and search.strip():
        term = f"%{search.strip()}%"
        filters.append(
            or_(
                JobDescription.title.ilike(term),
                JobDescription.company.ilike(term),
                Resume.original_filename.ilike(term),
            )
        )
    if scoring_method and scoring_method.strip():
        filters.append(MatchingAnalysis.scoring_method == scoring_method.strip())
    if date_from is not None:
        filters.append(MatchingAnalysis.created_at >= date_from)
    if date_to is not None:
        filters.append(MatchingAnalysis.created_at <= date_to)

    for condition in filters:
        stmt = stmt.where(condition)
        count_stmt = count_stmt.where(condition)

    sort_col = (
        MatchingAnalysis.combined_score
        if sort_by == "combined_score"
        else MatchingAnalysis.created_at
    )
    order_clause = asc(sort_col) if sort_order == "asc" else desc(sort_col)

    total = int(db.scalar(count_stmt) or 0)
    rows = db.execute(stmt.order_by(order_clause).limit(limit).offset(offset)).all()

    items = [
        AnalysisHistoryItem(
            analysis_id=analysis.id,
            document_id=analysis.resume_id,
            resume_filename=resume_filename,
            job_id=analysis.job_id,
            job_title=job_title,
            company=company,
            tfidf_score=analysis.tfidf_score,
            semantic_score=analysis.semantic_score,
            combined_score=analysis.combined_score,
            scoring_method=analysis.scoring_method,
            semantic_available=analysis.semantic_available,
            matching_skills_count=len(analysis.matching_skills or []),
            missing_skills_count=len(analysis.missing_skills or []),
            status=analysis.status,
            created_at=analysis.created_at,
        )
        for analysis, resume_filename, job_title, company in rows
    ]
    return AnalysisHistoryListResponse(
        total=total, limit=limit, offset=offset, items=items
    )


def get_analysis_detail(
    analysis_id: str,
    db: Session,
    session_id: str | None = None,
) -> AnalysisDetailResponse:
    """Retrieve a single persisted matching analysis with resume/job labels."""
    stmt = (
        select(
            MatchingAnalysis,
            Resume.original_filename,
            JobDescription.title,
            JobDescription.company,
        )
        .join(Resume, MatchingAnalysis.resume_id == Resume.id)
        .join(JobDescription, MatchingAnalysis.job_id == JobDescription.id)
        .where(MatchingAnalysis.id == analysis_id)
    )
    if session_id is not None:
        stmt = stmt.where(MatchingAnalysis.session_id == session_id)
    row = db.execute(stmt).first()

    if row is None:
        raise ResumeValidationError(
            f"Matching analysis '{analysis_id}' was not found.",
            status_code=404,
        )

    analysis, resume_filename, job_title, company = row
    return AnalysisDetailResponse(
        analysis_id=analysis.id,
        document_id=analysis.resume_id,
        resume_filename=resume_filename,
        job_id=analysis.job_id,
        job_title=job_title,
        company=company,
        tfidf_score=analysis.tfidf_score,
        semantic_score=analysis.semantic_score,
        combined_score=analysis.combined_score,
        scoring_method=analysis.scoring_method,
        semantic_available=analysis.semantic_available,
        fallback_warning=analysis.fallback_warning,
        matching_skills=list(analysis.matching_skills or []),
        missing_skills=list(analysis.missing_skills or []),
        score_explanation=analysis.score_explanation,
        status=analysis.status,
        created_at=analysis.created_at,
    )


def delete_analysis(
    analysis_id: str,
    db: Session,
    session_id: str | None = None,
) -> DeleteResponse:
    """Delete a persisted matching analysis, cascade its skill gaps, and clean up unreferenced jobs."""
    row = db.get(MatchingAnalysis, analysis_id)
    if row is None or (session_id is not None and row.session_id != session_id):
        raise ResumeValidationError(
            f"Matching analysis '{analysis_id}' was not found.",
            status_code=404,
        )

    job_id = row.job_id
    try:
        db.delete(row)
        db.flush()
        _cleanup_unreferenced_jobs({job_id}, db)
        db.commit()
    except Exception:
        db.rollback()
        raise

    return DeleteResponse(status="deleted", deleted_id=analysis_id)
