"""Job description validation, DB persistence, and skill analysis service."""

import uuid

from pydantic import BaseModel
from sqlalchemy.orm import Session

from backend.app.core.config import Settings
from backend.app.db.models import JobDescription
from backend.app.ml.skill_extractor import ExtractedSkill, SkillExtractor
from backend.app.services.pdf_ingestion import ResumeValidationError
from backend.app.services.skill_service import get_skill_extractor


class JobAnalyzeRequest(BaseModel):
    """Input payload for POST /api/v1/jobs/analyze."""

    title: str
    company: str | None = None
    description: str


class JobRecord(BaseModel):
    """Domain representation of a persisted job description."""

    job_id: str
    title: str
    company: str | None = None
    description: str
    extracted_skills: list[ExtractedSkill]


class JobAnalyzeResponse(BaseModel):
    """Structured response for job description analysis."""

    job_id: str
    title: str
    company: str | None = None
    description_length: int
    extracted_skills: list[ExtractedSkill]
    status: str


def analyze_and_store_job(
    payload: JobAnalyzeRequest,
    settings: Settings,
    db: Session,
    extractor: SkillExtractor | None = None,
    session_id: str | None = None,
) -> JobAnalyzeResponse:
    """Validate job description input, extract skills, and persist to SQLite."""
    title = payload.title.strip()
    if not title:
        raise ResumeValidationError("Job title must not be empty.", status_code=400)
    if len(title) > 200:
        raise ResumeValidationError(
            "Job title exceeds maximum length of 200 characters.",
            status_code=400,
        )

    description = payload.description.strip()
    if not description:
        raise ResumeValidationError(
            "Job description must not be empty.",
            status_code=400,
        )
    if len(description) > settings.max_job_description_length:
        raise ResumeValidationError(
            f"Job description exceeds maximum length of {settings.max_job_description_length} characters.",
            status_code=400,
        )

    company = payload.company.strip() if payload.company else None
    if company == "":
        company = None

    active_extractor = extractor or get_skill_extractor()
    extracted_skills = active_extractor.extract_from_text(
        description, context_mode="job"
    )

    job_id = uuid.uuid4().hex
    job_row = JobDescription(
        id=job_id,
        title=title,
        company=company,
        description_text=description,
        extracted_skills=[s.model_dump() for s in extracted_skills],
        session_id=session_id,
    )

    try:
        db.add(job_row)
        db.commit()
    except Exception:
        db.rollback()
        raise

    return JobAnalyzeResponse(
        job_id=job_id,
        title=title,
        company=company,
        description_length=len(description),
        extracted_skills=extracted_skills,
        status="analyzed",
    )


def get_job_record(
    job_id: str,
    db: Session,
    session_id: str | None = None,
) -> JobRecord:
    """Retrieve a stored job description record by job_id."""
    job_row = db.get(JobDescription, job_id)
    if job_row is None or (session_id is not None and job_row.session_id != session_id):
        raise ResumeValidationError(
            f"Job description '{job_id}' was not found.",
            status_code=404,
        )

    return JobRecord(
        job_id=job_row.id,
        title=job_row.title,
        company=job_row.company,
        description=job_row.description_text,
        extracted_skills=[
            ExtractedSkill.model_validate(item)
            for item in (job_row.extracted_skills or [])
        ],
    )
