"""Application configuration settings for CareerMatch AI."""

import os
import secrets
from functools import lru_cache
from pathlib import Path

from pydantic import BaseModel, Field

PROJECT_ROOT: Path = Path(__file__).resolve().parents[3]
IS_VERCEL_SERVERLESS: bool = os.getenv("VERCEL") == "1" or bool(
    os.getenv("VERCEL_ENV")
)
_DEFAULT_DATA_ROOT: Path = (
    Path("/tmp/careermatch_data") if IS_VERCEL_SERVERLESS else (PROJECT_ROOT / "data")
)

DEFAULT_UPLOAD_DIR: Path = Path(
    os.getenv("CAREERMATCH_UPLOAD_DIR", str(_DEFAULT_DATA_ROOT / "uploads"))
)
DEFAULT_JOBS_DIR: Path = Path(
    os.getenv("CAREERMATCH_JOBS_DIR", str(_DEFAULT_DATA_ROOT / "jobs"))
)
DEFAULT_ANALYSES_DIR: Path = Path(
    os.getenv("CAREERMATCH_ANALYSES_DIR", str(_DEFAULT_DATA_ROOT / "analyses"))
)
DEFAULT_MODEL_CACHE_DIR: Path = Path(
    os.getenv("CAREERMATCH_MODEL_CACHE_DIR", str(PROJECT_ROOT / "data" / "models"))
)
DEFAULT_DB_PATH: Path = _DEFAULT_DATA_ROOT / "db" / "careermatch.db"


def _resolve_database_url() -> str:
    raw = (
        os.getenv("CAREERMATCH_DATABASE_URL")
        or os.getenv("POSTGRES_URL")
        or os.getenv("DATABASE_URL")
        or ""
    ).strip()
    if not raw:
        if IS_VERCEL_SERVERLESS and os.getenv(
            "CAREERMATCH_ALLOW_EPHEMERAL_SQLITE", "false"
        ).lower() not in ("1", "true", "yes"):
            raise RuntimeError(
                "Supabase PostgreSQL configuration is required in serverless production "
                "(set CAREERMATCH_DATABASE_URL or POSTGRES_URL)."
            )
        return f"sqlite:///{DEFAULT_DB_PATH.as_posix()}"
    if raw.startswith("postgres://"):
        return "postgresql+psycopg2://" + raw.removeprefix("postgres://")
    if raw.startswith("postgresql://"):
        return "postgresql+psycopg2://" + raw.removeprefix("postgresql://")
    return raw


def _resolve_demo_session_secret() -> str:
    secret = os.getenv("CAREERMATCH_DEMO_SESSION_SECRET", "").strip()
    if secret:
        return secret
    if IS_VERCEL_SERVERLESS:
        raise RuntimeError(
            "CAREERMATCH_DEMO_SESSION_SECRET must be set in serverless production."
        )
    return secrets.token_urlsafe(32)


class Settings(BaseModel):
    """Runtime configuration for CareerMatch AI."""

    app_name: str = "CareerMatch AI"
    app_version: str = "1.0.0"
    app_description: str = (
        "AI-powered resume intelligence and job matching platform "
        "using Python, NLP, and Machine Learning."
    )
    database_url: str = Field(default_factory=_resolve_database_url)
    is_serverless: bool = IS_VERCEL_SERVERLESS
    supabase_url: str = (
        os.getenv("CAREERMATCH_SUPABASE_URL") or os.getenv("SUPABASE_URL") or ""
    ).rstrip("/")
    supabase_service_role_key: str = (
        os.getenv("CAREERMATCH_SUPABASE_SERVICE_ROLE_KEY")
        or os.getenv("SUPABASE_SERVICE_ROLE_KEY")
        or ""
    )
    supabase_storage_bucket: str = os.getenv(
        "CAREERMATCH_SUPABASE_STORAGE_BUCKET", "careermatch-resumes"
    )
    cron_secret: str = os.getenv("CRON_SECRET", "")
    upload_dir: Path = DEFAULT_UPLOAD_DIR
    jobs_dir: Path = DEFAULT_JOBS_DIR
    analyses_dir: Path = DEFAULT_ANALYSES_DIR
    model_cache_dir: Path = DEFAULT_MODEL_CACHE_DIR
    max_file_size_bytes: int = 10 * 1024 * 1024  # 10 MB
    max_page_count: int = 20
    max_extracted_text_chars: int = 250_000
    max_job_description_length: int = 50_000
    max_concurrent_inference: int = int(
        os.getenv("CAREERMATCH_MAX_CONCURRENT_INFERENCE", "4")
    )
    demo_mode: bool = os.getenv(
        "CAREERMATCH_DEMO_MODE",
        "true" if IS_VERCEL_SERVERLESS else "false",
    ).lower() in (
        "1",
        "true",
        "yes",
    )
    demo_session_ttl_minutes: int = int(
        os.getenv("CAREERMATCH_DEMO_SESSION_TTL_MINUTES", "60")
    )
    demo_session_secret: str = Field(default_factory=_resolve_demo_session_secret)
    demo_rate_limit_per_minute: int = int(
        os.getenv("CAREERMATCH_DEMO_RATE_LIMIT_PER_MINUTE", "20")
    )
    demo_max_analyses_total: int = int(
        os.getenv("CAREERMATCH_DEMO_MAX_ANALYSES_TOTAL", "200")
    )
    public_max_file_size_bytes: int = int(
        os.getenv("CAREERMATCH_PUBLIC_MAX_FILE_SIZE_BYTES", str(5 * 1024 * 1024))
    )
    public_max_page_count: int = int(
        os.getenv("CAREERMATCH_PUBLIC_MAX_PAGE_COUNT", "10")
    )
    public_max_extracted_text_chars: int = int(
        os.getenv("CAREERMATCH_PUBLIC_MAX_EXTRACTED_TEXT_CHARS", "120000")
    )
    public_max_job_description_length: int = int(
        os.getenv("CAREERMATCH_PUBLIC_MAX_JOB_DESCRIPTION_LENGTH", "20000")
    )
    public_max_active_sessions: int = int(
        os.getenv("CAREERMATCH_PUBLIC_MAX_ACTIVE_SESSIONS", "100")
    )
    public_max_resumes_per_session: int = int(
        os.getenv("CAREERMATCH_PUBLIC_MAX_RESUMES_PER_SESSION", "5")
    )
    public_max_analyses_per_session: int = int(
        os.getenv("CAREERMATCH_PUBLIC_MAX_ANALYSES_PER_SESSION", "20")
    )
    public_max_global_upload_bytes: int = int(
        os.getenv("CAREERMATCH_PUBLIC_MAX_GLOBAL_UPLOAD_BYTES", str(100 * 1024 * 1024))
    )
    public_session_create_rate_limit_per_minute: int = int(
        os.getenv("CAREERMATCH_PUBLIC_SESSION_RATE_LIMIT_PER_MINUTE", "10")
    )
    public_upload_rate_limit_per_minute: int = int(
        os.getenv("CAREERMATCH_PUBLIC_UPLOAD_RATE_LIMIT_PER_MINUTE", "5")
    )
    public_global_upload_rate_limit_per_minute: int = int(
        os.getenv("CAREERMATCH_PUBLIC_GLOBAL_UPLOAD_RATE_LIMIT_PER_MINUTE", "15")
    )
    public_inference_rate_limit_per_minute: int = int(
        os.getenv("CAREERMATCH_PUBLIC_INFERENCE_RATE_LIMIT_PER_MINUTE", "10")
    )
    public_global_inference_rate_limit_per_minute: int = int(
        os.getenv("CAREERMATCH_PUBLIC_GLOBAL_INFERENCE_RATE_LIMIT_PER_MINUTE", "30")
    )
    public_cleanup_interval_seconds: int = int(
        os.getenv("CAREERMATCH_PUBLIC_CLEANUP_INTERVAL_SECONDS", "300")
    )
    cors_origins: list[str] = [
        origin.strip()
        for origin in os.getenv(
            "CAREERMATCH_CORS_ORIGINS",
            "http://localhost:5173,http://127.0.0.1:5173",
        ).split(",")
        if origin.strip()
    ]
    allowed_extensions: tuple[str, ...] = (".pdf",)
    pdf_signature: bytes = b"%PDF-"
    embedding_model_name: str = "sentence-transformers/all-MiniLM-L6-v2"
    embedding_local_path: Path = DEFAULT_MODEL_CACHE_DIR / "all-MiniLM-L6-v2"
    embedding_device: str = "cpu"
    tfidf_weight: float = 0.4
    semantic_weight: float = 0.6
    quality_weight_structure: float = 0.25
    quality_weight_skills: float = 0.25
    quality_weight_experience: float = 0.20
    quality_weight_achievements: float = 0.15
    quality_weight_readability: float = 0.15


@lru_cache
def get_settings() -> Settings:
    """Return cached application settings."""
    return Settings()
