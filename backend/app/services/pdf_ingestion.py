"""Resume PDF validation, storage, and text extraction service using PyMuPDF."""

import hashlib
import logging
import uuid
from enum import Enum
from pathlib import Path

import pymupdf
from pydantic import BaseModel
from sqlalchemy.orm import Session

from backend.app.core.config import Settings
from backend.app.db.models import Resume
from backend.app.ml.skill_extractor import SkillExtractor
from backend.app.services.storage import (
    generate_safe_filename,
    resolve_safe_upload_path,
    sanitize_original_filename,
    store_validated_pdf,
)
from backend.app.services.supabase_storage import (
    delete_private_object,
    is_supabase_storage_configured,
    upload_private_object,
)

logger = logging.getLogger(__name__)


class ProcessingStatus(str, Enum):
    """Lifecycle statuses for uploaded resume documents."""

    UPLOADED = "uploaded"
    PROCESSING = "processing"
    READY = "ready"
    FAILED = "failed"


class PageText(BaseModel):
    """Extracted text for a single PDF page (1-based page numbering)."""

    page_number: int
    text: str
    has_text: bool


class ResumeUploadResponse(BaseModel):
    """Structured API response for resume PDF upload and extraction."""

    document_id: str
    original_filename: str
    status: ProcessingStatus
    total_pages: int
    extracted_text: str
    pages: list[PageText]
    message: str | None = None
    error: str | None = None


class ResumeValidationError(Exception):
    """Raised when an uploaded file fails validation."""

    def __init__(self, message: str, status_code: int = 400) -> None:
        super().__init__(message)
        self.message = message
        self.status_code = status_code


def validate_pdf_upload(
    filename: str | None,
    content: bytes,
    settings: Settings,
    max_file_size_bytes: int | None = None,
) -> str:
    """Validate extension, size, emptiness, and PDF magic signature."""
    safe_display_name = sanitize_original_filename(filename)

    if Path(safe_display_name).suffix.lower() not in settings.allowed_extensions:
        raise ResumeValidationError(
            "Invalid file type. Only PDF (.pdf) files are allowed.",
            status_code=400,
        )

    if len(content) == 0:
        raise ResumeValidationError(
            "Uploaded file is empty.",
            status_code=400,
        )

    size_limit = max_file_size_bytes or settings.max_file_size_bytes
    if len(content) > size_limit:
        if size_limit >= 1024 * 1024:
            limit_str = f"{size_limit // (1024 * 1024)} MB"
        else:
            limit_str = f"{size_limit} bytes"
        raise ResumeValidationError(
            f"File exceeds the maximum allowed size of {limit_str}.",
            status_code=413,
        )

    if not content.startswith(settings.pdf_signature):
        raise ResumeValidationError(
            "Invalid PDF file signature.",
            status_code=400,
        )

    return safe_display_name


def extract_text_from_pdf_bytes(
    content: bytes,
    max_page_count: int,
    document_id: str,
    max_extracted_text_chars: int = 250_000,
) -> tuple[int, list[PageText], str, str | None]:
    """Validate PDF structure and extract page-wise text using PyMuPDF."""
    try:
        doc = pymupdf.open(stream=content, filetype="pdf")
    except Exception as exc:
        logger.warning("Failed to open PDF document_id=%s: %s", document_id, type(exc).__name__)
        raise ResumeValidationError(
            "The uploaded PDF is corrupted or unreadable.",
            status_code=400,
        ) from exc

    try:
        if getattr(doc, "is_encrypted", False):
            raise ResumeValidationError(
                "Encrypted or password-protected PDFs are not supported.",
                status_code=400,
            )

        total_pages = len(doc)
        if total_pages == 0:
            raise ResumeValidationError(
                "The uploaded PDF contains no pages.",
                status_code=400,
            )

        if total_pages > max_page_count:
            raise ResumeValidationError(
                f"PDF exceeds the maximum allowed page count of {max_page_count} pages.",
                status_code=400,
            )

        pages: list[PageText] = []
        non_empty_chunks: list[str] = []
        total_chars = 0

        for index in range(total_pages):
            page = doc.load_page(index)
            raw_text = page.get_text("text") or ""
            cleaned_text = raw_text.strip()
            has_text = bool(cleaned_text)
            if has_text:
                total_chars += len(cleaned_text)
                if total_chars > max_extracted_text_chars:
                    raise ResumeValidationError(
                        f"Extracted text exceeds the maximum allowed limit of {max_extracted_text_chars} characters.",
                        status_code=413,
                    )
                non_empty_chunks.append(cleaned_text)
            pages.append(
                PageText(
                    page_number=index + 1,
                    text=cleaned_text,
                    has_text=has_text,
                )
            )

        combined_text = "\n\n".join(non_empty_chunks)
        message: str | None = None
        if not combined_text:
            message = (
                "No extractable text found in the PDF. "
                "The document may be scanned or image-based; OCR is not yet supported."
            )

        return total_pages, pages, combined_text, message
    finally:
        doc.close()


def ingest_resume_pdf(
    filename: str | None,
    content: bytes,
    settings: Settings,
    db: Session | None = None,
    extractor: SkillExtractor | None = None,
    session_id: str | None = None,
    max_file_size_bytes: int | None = None,
    max_page_count: int | None = None,
    max_extracted_text_chars: int | None = None,
    document_id: str | None = None,
    already_stored_in_supabase: bool = False,
) -> ResumeUploadResponse:
    """Validate, store, extract text/skills, and persist a resume PDF."""
    safe_display_name = validate_pdf_upload(
        filename,
        content,
        settings,
        max_file_size_bytes=max_file_size_bytes,
    )
    document_id = document_id or uuid.uuid4().hex
    stored_path: Path | None = None
    stored_in_supabase = False

    try:
        logger.info("Processing uploaded resume document_id=%s", document_id)

        total_pages, pages, combined_text, message = extract_text_from_pdf_bytes(
            content=content,
            max_page_count=max_page_count or settings.max_page_count,
            document_id=document_id,
            max_extracted_text_chars=(
                max_extracted_text_chars or settings.max_extracted_text_chars
            ),
        )

        active_extractor = extractor or SkillExtractor()
        extracted_skills = active_extractor.extract_from_pages(
            [(p.page_number, p.text) for p in pages]
        )

        if session_id and is_supabase_storage_configured(settings):
            if not already_stored_in_supabase:
                upload_private_object(session_id, document_id, content, settings)
            stored_in_supabase = True
        else:
            stored_path = store_validated_pdf(
                content=content,
                upload_dir=settings.upload_dir,
                document_id=document_id,
            )

        if db is not None:
            content_hash = hashlib.sha256(content).hexdigest()
            resume_row = Resume(
                id=document_id,
                original_filename=safe_display_name,
                stored_filename=generate_safe_filename(document_id, ".pdf"),
                content_hash=content_hash,
                extracted_text=combined_text,
                pages_json=[p.model_dump() for p in pages],
                page_count=total_pages,
                extracted_skills=[s.model_dump() for s in extracted_skills],
                processing_status=ProcessingStatus.READY.value,
                session_id=session_id,
                error_message=message,
            )
            try:
                db.add(resume_row)
                db.commit()
            except Exception:
                db.rollback()
                if stored_in_supabase and session_id:
                    delete_private_object(session_id, document_id, settings)
                if stored_path is not None and stored_path.exists():
                    stored_path.unlink(missing_ok=True)
                raise

        return ResumeUploadResponse(
            document_id=document_id,
            original_filename=safe_display_name,
            status=ProcessingStatus.READY,
            total_pages=total_pages,
            extracted_text=combined_text,
            pages=pages,
            message=message,
            error=None,
        )
    except ResumeValidationError:
        raise
    except Exception as exc:
        logger.error(
            "Unexpected error processing document_id=%s: %s",
            document_id,
            type(exc).__name__,
        )
        return ResumeUploadResponse(
            document_id=document_id,
            original_filename=safe_display_name,
            status=ProcessingStatus.FAILED,
            total_pages=0,
            extracted_text="",
            pages=[],
            message=None,
            error="An unexpected error occurred while processing the PDF.",
        )


def delete_resume_file_if_exists(document_id: str, settings: Settings) -> None:
    """Safely remove stored PDF file for a deleted resume."""
    safe_filename = generate_safe_filename(document_id, ".pdf")
    stored_path = resolve_safe_upload_path(settings.upload_dir, safe_filename)
    if stored_path.exists() and stored_path.is_file():
        stored_path.unlink(missing_ok=True)


def stage_resume_file_deletion(
    document_id: str,
    settings: Settings,
) -> tuple[Path, Path] | None:
    """Move a stored PDF to a temporary '.deleting' path before DB commit for atomic cleanup."""
    safe_filename = generate_safe_filename(document_id, ".pdf")
    stored_path = resolve_safe_upload_path(settings.upload_dir, safe_filename)
    if not stored_path.exists() or not stored_path.is_file():
        return None
    staged_path = resolve_safe_upload_path(settings.upload_dir, f"{safe_filename}.deleting")
    stored_path.replace(staged_path)
    return stored_path, staged_path
