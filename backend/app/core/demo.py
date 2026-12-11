"""Public mode helpers: signed anonymous sessions, TTL cleanup, PDF purging, and rate limiting."""

import hashlib
import hmac
import logging
import re
import secrets
import threading
import time
from collections import defaultdict, deque
from datetime import datetime, timedelta, timezone

from fastapi import HTTPException, Request, Response, status
from sqlalchemy import asc, delete, func, or_, select
from sqlalchemy.orm import Session

from backend.app.core.config import Settings
from backend.app.db.models import (
    DemoSession,
    JobDescription,
    MatchingAnalysis,
    Resume,
    ResumeImprovementReport,
)
from backend.app.ml.skill_extractor import SkillExtractor
from backend.app.services.storage import generate_safe_filename, resolve_safe_upload_path

logger = logging.getLogger(__name__)

DEMO_SEED_SESSION_ID = "demo_seed"
_VALID_SESSION_ID_RE = re.compile(r"^pub_[A-Za-z0-9_-]{16,48}$")

DEMO_SYNTHETIC_RESUMES: tuple[dict, ...] = (
    {
        "id": "demo_backend_jordan",
        "original_filename": "jordan_taylor_backend_demo.pdf",
        "stored_filename": "demo_backend_jordan.pdf",
        "page_count": 1,
        "extracted_text": (
            "Jordan Taylor | jordan.taylor@example.com | github.com/jordantaylor\n"
            "Summary\n"
            "Backend Python engineer focused on REST APIs, relational data modeling, and containerized deployments.\n"
            "Experience\n"
            "- Worked on FastAPI microservices for document ingestion and reporting workflows.\n"
            "- Built PostgreSQL schemas and SQLAlchemy ORM models handling 450+ daily requests.\n"
            "- Helped with Docker containerization and GitHub Actions CI/CD test suites.\n"
            "Skills\n"
            "Python, FastAPI, PostgreSQL, SQLAlchemy, Docker, Git, Linux, REST API\n"
            "Education\n"
            "B.S. in Computer Science, Example State University"
        ),
    },
    {
        "id": "demo_ml_priya",
        "original_filename": "priya_nair_ml_demo.pdf",
        "stored_filename": "demo_ml_priya.pdf",
        "page_count": 1,
        "extracted_text": (
            "Priya Nair | priya.nair@example.com | linkedin.com/in/priyanair-demo\n"
            "Summary\n"
            "Applied AI/ML engineer experienced in NLP pipelines, sentence embeddings, and Python backend services.\n"
            "Experience\n"
            "- Built document similarity pipelines using Scikit-learn TF-IDF and PyTorch transformers.\n"
            "- Implemented RAG retrieval workflows and Large Language Models evaluation scripts.\n"
            "- Worked on FastAPI inference endpoints and pytest regression suites.\n"
            "Skills\n"
            "Python, Machine Learning, NLP, PyTorch, Scikit-learn, Large Language Models, RAG, FastAPI, SQL\n"
            "Education\n"
            "M.S. in Data Science, Example Technical Institute"
        ),
    },
    {
        "id": "demo_fullstack_sam",
        "original_filename": "sam_rivera_fullstack_demo.pdf",
        "stored_filename": "demo_fullstack_sam.pdf",
        "page_count": 1,
        "extracted_text": (
            "Sam Rivera | sam.rivera@example.com | github.com/samrivera-demo\n"
            "Summary\n"
            "Full-stack software engineer building accessible TypeScript/React interfaces and Python APIs.\n"
            "Experience\n"
            "- Built responsive React and TypeScript dashboards integrated with FastAPI backends.\n"
            "- Helped with Node.js tooling, CSS design systems, and SQLite persistence.\n"
            "- Contributed to automated end-to-end testing and Git code reviews.\n"
            "Skills\n"
            "TypeScript, React, JavaScript, HTML, CSS, Node.js, Python, FastAPI, SQLite, Git\n"
            "Education\n"
            "B.Tech in Information Technology, Example Institute"
        ),
    },
)


class DemoRateLimiter:
    """In-memory per-session sliding-window rate limiter for public demo mode."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._hits: dict[str, deque[float]] = defaultdict(deque)

    def check(self, key: str, limit_per_minute: int) -> None:
        """Raise HTTP 429 if key exceeded limit_per_minute within the last 60s."""
        now = time.monotonic()
        cutoff = now - 60.0
        with self._lock:
            bucket = self._hits[key]
            while bucket and bucket[0] < cutoff:
                bucket.popleft()
            if len(bucket) >= max(1, limit_per_minute):
                raise HTTPException(
                    status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                    detail="Demo rate limit reached. Please wait a minute before submitting more requests.",
                )
            bucket.append(now)


demo_rate_limiter = DemoRateLimiter()
session_create_rate_limiter = DemoRateLimiter()
upload_rate_limiter = DemoRateLimiter()
inference_rate_limiter = DemoRateLimiter()


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


def _as_utc(dt: datetime) -> datetime:
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def _sign_session_id(session_id: str, secret: str) -> str:
    sig = hmac.new(
        secret.encode("utf-8"),
        session_id.encode("utf-8"),
        hashlib.sha256,
    ).hexdigest()[:32]
    return f"{session_id}.{sig}"


def _verify_signed_token(raw_token: str, secret: str) -> str | None:
    parts = raw_token.strip().split(".")
    if len(parts) != 2:
        return None
    session_id, provided_sig = parts
    if not _VALID_SESSION_ID_RE.match(session_id) or len(provided_sig) != 32:
        return None
    expected_sig = hmac.new(
        secret.encode("utf-8"),
        session_id.encode("utf-8"),
        hashlib.sha256,
    ).hexdigest()[:32]
    if not hmac.compare_digest(provided_sig, expected_sig):
        return None
    return session_id


def _safe_unlink_resume_pdf(document_id: str, settings: Settings) -> bool:
    """Remove an uploaded PDF from disk, recovering gracefully on OSError."""
    try:
        safe_filename = generate_safe_filename(document_id, ".pdf")
        stored_path = resolve_safe_upload_path(settings.upload_dir, safe_filename)
        if stored_path.exists() and stored_path.is_file():
            stored_path.unlink(missing_ok=True)
        return True
    except OSError:
        logger.warning("Failed to delete expired or session PDF for document_id=%s", document_id)
        return False


def create_demo_session(
    request: Request,
    response: Response,
    settings: Settings,
    db: Session,
) -> tuple[str, str, datetime]:
    """Create a cryptographically signed anonymous session with bounded capacity."""
    client_ip = request.client.host if request.client and request.client.host else "unknown"
    session_create_rate_limiter.check(
        f"ip:{client_ip}",
        settings.public_session_create_rate_limit_per_minute,
    )

    cleanup_expired_demo_records(db, settings)

    active_count = int(
        db.scalar(select(func.count()).select_from(DemoSession)) or 0
    )
    if active_count >= max(1, settings.public_max_active_sessions):
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Public service is currently at session capacity. Please try again shortly.",
        )

    now = _utc_now()
    ttl_minutes = max(5, settings.demo_session_ttl_minutes)
    expires_at = now + timedelta(minutes=ttl_minutes)
    session_id = f"pub_{secrets.token_urlsafe(18)}"
    signed_token = _sign_session_id(session_id, settings.demo_session_secret)

    db.add(
        DemoSession(
            id=session_id,
            created_at=now,
            last_seen_at=now,
            expires_at=expires_at,
        )
    )
    db.commit()

    response.headers["X-Demo-Session"] = signed_token
    return session_id, signed_token, expires_at


def resolve_demo_session(
    request: Request,
    response: Response,
    settings: Settings,
    db: Session,
    *,
    allow_auto_create: bool = False,
) -> str | None:
    """Validate server-issued anonymous session when demo_mode=True, else None."""
    if not settings.demo_mode:
        return None

    raw = request.headers.get("X-Demo-Session", "").strip()
    if not raw:
        if not allow_auto_create:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Valid anonymous session credential is required.",
            )
        session_id, _, _ = create_demo_session(request, response, settings, db)
        return session_id

    session_id = _verify_signed_token(raw, settings.demo_session_secret)
    if session_id is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or forged anonymous session credential.",
        )

    session_row = db.get(DemoSession, session_id)
    now = _utc_now()
    if session_row is None or _as_utc(session_row.expires_at) <= now:
        if session_row is not None:
            delete_session_data(session_id=session_id, settings=settings, db=db)
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Anonymous session has expired. Please start a new session.",
        )

    session_row.last_seen_at = now
    db.commit()
    response.headers["X-Demo-Session"] = raw
    return session_id


def delete_session_data(
    session_id: str,
    settings: Settings,
    db: Session,
) -> dict[str, int]:
    """Immediately delete all uploaded PDFs and database records for one session."""
    if not session_id or session_id == DEMO_SEED_SESSION_ID:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Shared sample data cannot be deleted.",
        )

    resume_ids = [
        row[0]
        for row in db.execute(
            select(Resume.id).where(Resume.session_id == session_id)
        ).all()
    ]
    for doc_id in resume_ids:
        _safe_unlink_resume_pdf(doc_id, settings)

    res_reports = db.execute(
        delete(ResumeImprovementReport).where(
            ResumeImprovementReport.session_id == session_id
        )
    )
    res_analyses = db.execute(
        delete(MatchingAnalysis).where(MatchingAnalysis.session_id == session_id)
    )
    res_jobs = db.execute(
        delete(JobDescription).where(JobDescription.session_id == session_id)
    )
    res_resumes = db.execute(
        delete(Resume).where(
            Resume.session_id == session_id,
            Resume.id != DEMO_SEED_SESSION_ID,
        )
    )
    db.execute(delete(DemoSession).where(DemoSession.id == session_id))
    db.commit()

    return {
        "deleted_resumes": int(res_resumes.rowcount or 0),
        "deleted_jobs": int(res_jobs.rowcount or 0),
        "deleted_analyses": int(res_analyses.rowcount or 0),
        "deleted_reports": int(res_reports.rowcount or 0),
    }


def seed_demo_resumes(db: Session) -> None:
    """Idempotently seed synthetic sample resumes for public demo mode."""
    extractor = SkillExtractor()
    for item in DEMO_SYNTHETIC_RESUMES:
        existing = db.get(Resume, item["id"])
        if existing is not None:
            continue
        text = item["extracted_text"]
        skills = extractor.extract_from_pages([(1, text)], context_mode="resume")
        row = Resume(
            id=item["id"],
            original_filename=item["original_filename"],
            stored_filename=item["stored_filename"],
            content_hash=None,
            extracted_text=text,
            pages_json=[{"page_number": 1, "text": text, "has_text": True}],
            page_count=item["page_count"],
            extracted_skills=[s.model_dump() for s in skills],
            processing_status="ready",
            session_id=DEMO_SEED_SESSION_ID,
            error_message=None,
        )
        db.add(row)
    db.commit()


def cleanup_expired_demo_records(db: Session, settings: Settings) -> None:
    """Purge expired sessions, their PDFs/records, and enforce bounded storage cap."""
    if not settings.demo_mode:
        return

    now = _utc_now()
    cutoff = now - timedelta(minutes=max(5, settings.demo_session_ttl_minutes))
    try:
        expired_session_ids = {
            row[0]
            for row in db.execute(
                select(DemoSession.id).where(DemoSession.expires_at < now)
            ).all()
        }

        expired_resume_rows = db.execute(
            select(Resume.id).where(
                Resume.session_id.is_not(None),
                Resume.session_id != DEMO_SEED_SESSION_ID,
                or_(
                    Resume.session_id.in_(expired_session_ids) if expired_session_ids else False,
                    Resume.created_at < cutoff,
                ),
            )
        ).all()
        for (doc_id,) in expired_resume_rows:
            _safe_unlink_resume_pdf(doc_id, settings)

        session_cond_reports = (
            ResumeImprovementReport.session_id.in_(expired_session_ids)
            if expired_session_ids
            else False
        )
        db.execute(
            delete(ResumeImprovementReport).where(
                ResumeImprovementReport.session_id.is_not(None),
                ResumeImprovementReport.session_id != DEMO_SEED_SESSION_ID,
                or_(session_cond_reports, ResumeImprovementReport.created_at < cutoff),
            )
        )

        session_cond_analyses = (
            MatchingAnalysis.session_id.in_(expired_session_ids)
            if expired_session_ids
            else False
        )
        db.execute(
            delete(MatchingAnalysis).where(
                MatchingAnalysis.session_id.is_not(None),
                MatchingAnalysis.session_id != DEMO_SEED_SESSION_ID,
                or_(session_cond_analyses, MatchingAnalysis.created_at < cutoff),
            )
        )

        session_cond_jobs = (
            JobDescription.session_id.in_(expired_session_ids)
            if expired_session_ids
            else False
        )
        db.execute(
            delete(JobDescription).where(
                JobDescription.session_id.is_not(None),
                JobDescription.session_id != DEMO_SEED_SESSION_ID,
                or_(session_cond_jobs, JobDescription.created_at < cutoff),
            )
        )

        session_cond_resumes = (
            Resume.session_id.in_(expired_session_ids)
            if expired_session_ids
            else False
        )
        db.execute(
            delete(Resume).where(
                Resume.session_id.is_not(None),
                Resume.session_id != DEMO_SEED_SESSION_ID,
                or_(session_cond_resumes, Resume.created_at < cutoff),
            )
        )

        if expired_session_ids:
            db.execute(
                delete(DemoSession).where(DemoSession.id.in_(expired_session_ids))
            )

        # Enforce bounded total demo analyses cap by removing oldest visitor analyses.
        total = db.execute(
            select(func.count())
            .select_from(MatchingAnalysis)
            .where(MatchingAnalysis.session_id.is_not(None))
        ).scalar_one()
        excess = total - settings.demo_max_analyses_total
        if excess > 0:
            oldest_ids = [
                row[0]
                for row in db.execute(
                    select(MatchingAnalysis.id)
                    .where(MatchingAnalysis.session_id.is_not(None))
                    .order_by(asc(MatchingAnalysis.created_at))
                    .limit(excess)
                ).all()
            ]
            if oldest_ids:
                db.execute(
                    delete(MatchingAnalysis).where(MatchingAnalysis.id.in_(oldest_ids))
                )
        db.commit()
    except Exception:
        db.rollback()
