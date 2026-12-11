"""Service layer integrating DB-stored resumes with NLP skill extraction."""

from collections import defaultdict
from functools import lru_cache

from pydantic import BaseModel
from sqlalchemy.orm import Session

from backend.app.core.config import Settings
from backend.app.db.models import Resume
from backend.app.ml.skill_extractor import ExtractedSkill, SkillExtractor
from backend.app.services.pdf_ingestion import (
    ResumeValidationError,
    extract_text_from_pdf_bytes,
)
from backend.app.services.storage import (
    generate_safe_filename,
    resolve_safe_upload_path,
)


class SkillExtractionResponse(BaseModel):
    """Structured API response for resume skill extraction."""

    document_id: str
    total_skills: int
    skills: list[ExtractedSkill]
    categories: dict[str, list[str]]
    status: str


@lru_cache
def get_skill_extractor() -> SkillExtractor:
    """Return a cached SkillExtractor instance."""
    return SkillExtractor()


def extract_skills_for_document(
    document_id: str,
    settings: Settings,
    db: Session | None = None,
    extractor: SkillExtractor | None = None,
) -> SkillExtractionResponse:
    """Load a stored resume by document_id, extract categorized skills, and persist."""
    active_extractor = extractor or get_skill_extractor()
    resume_row: Resume | None = db.get(Resume, document_id) if db is not None else None

    if resume_row is not None:
        page_inputs = [
            (int(p["page_number"]), str(p["text"]))
            for p in (resume_row.pages_json or [])
        ]
        if not page_inputs and resume_row.extracted_text:
            page_inputs = [(1, resume_row.extracted_text)]
        extracted_skills = active_extractor.extract_from_pages(page_inputs)

        if db is not None:
            try:
                resume_row.extracted_skills = [s.model_dump() for s in extracted_skills]
                db.commit()
            except Exception:
                db.rollback()
                raise
    else:
        safe_filename = generate_safe_filename(document_id, ".pdf")
        stored_path = resolve_safe_upload_path(settings.upload_dir, safe_filename)
        if not stored_path.exists() or not stored_path.is_file():
            raise ResumeValidationError(
                f"Resume document '{document_id}' was not found.",
                status_code=404,
            )
        pdf_bytes = stored_path.read_bytes()
        _, pages, _, _ = extract_text_from_pdf_bytes(
            content=pdf_bytes,
            max_page_count=settings.max_page_count,
            document_id=document_id,
        )
        extracted_skills = active_extractor.extract_from_pages(
            [(page.page_number, page.text) for page in pages]
        )

    categorized: dict[str, list[str]] = defaultdict(list)
    for skill in extracted_skills:
        categorized[skill.category].append(skill.name)

    return SkillExtractionResponse(
        document_id=document_id,
        total_skills=len(extracted_skills),
        skills=extracted_skills,
        categories=dict(categorized),
        status="completed",
    )
