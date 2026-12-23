"""CareerMatch AI FastAPI application entrypoint."""

from contextlib import asynccontextmanager
import threading

from fastapi import Depends, FastAPI, Request, Response
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

from backend.app.api.improvements import router as improvements_router
from backend.app.api.jobs import router as jobs_router
from backend.app.api.matching import router as matching_router
from backend.app.api.resumes import router as resumes_router
from backend.app.api.sessions import router as sessions_router
from backend.app.core.config import Settings, get_settings
from backend.app.core.demo import cleanup_expired_demo_records, seed_demo_resumes
from backend.app.db.session import get_session_factory, init_db

_settings: Settings = get_settings()
APP_NAME: str = _settings.app_name
APP_VERSION: str = _settings.app_version
APP_DESCRIPTION: str = _settings.app_description


class RootResponse(BaseModel):
    """Response schema for the root endpoint."""

    name: str
    version: str
    status: str
    demo_mode: bool = False


class HealthResponse(BaseModel):
    """Response schema for the health check endpoint."""

    status: str
    api_status: str
    demo_mode: bool = False


def create_app() -> FastAPI:
    """Create and configure the FastAPI application instance."""
    settings = get_settings()
    init_db(settings.database_url)
    if settings.demo_mode:
        session_factory = get_session_factory(settings.database_url)
        with session_factory() as db:
            seed_demo_resumes(db)
            cleanup_expired_demo_records(db, settings)
    @asynccontextmanager
    async def lifespan(_app: FastAPI):
        stop_event = threading.Event()
        cleanup_thread: threading.Thread | None = None
        if settings.demo_mode and not settings.is_serverless:
            interval = max(30, settings.public_cleanup_interval_seconds)

            def _cleanup_loop() -> None:
                while not stop_event.wait(interval):
                    active_settings = get_settings()
                    sf = get_session_factory(active_settings.database_url)
                    with sf() as db:
                        cleanup_expired_demo_records(db, active_settings)

            cleanup_thread = threading.Thread(
                target=_cleanup_loop,
                name="demo-session-cleanup",
                daemon=True,
            )
            cleanup_thread.start()
        try:
            yield
        finally:
            stop_event.set()
            if cleanup_thread is not None:
                cleanup_thread.join(timeout=1.0)

    application = FastAPI(
        title=settings.app_name,
        version=settings.app_version,
        description=settings.app_description,
        lifespan=lifespan,
    )

    application.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_credentials=True,
        allow_methods=["GET", "POST", "DELETE", "OPTIONS"],
        allow_headers=["Content-Type", "Accept", "X-Demo-Session"],
        expose_headers=["X-Demo-Session"],
    )

    @application.middleware("http")
    async def add_security_headers(request: Request, call_next) -> Response:
        response: Response = await call_next(request)
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
        response.headers["Permissions-Policy"] = "camera=(), microphone=(), geolocation=()"
        return response

    @application.get("/", response_model=RootResponse, tags=["General"])
    def read_root(
        active_settings: Settings = Depends(get_settings),
    ) -> RootResponse:
        """Return basic application metadata and running status."""
        return RootResponse(
            name=active_settings.app_name,
            version=active_settings.app_version,
            status="running",
            demo_mode=active_settings.demo_mode,
        )

    @application.get("/api/v1/info", response_model=RootResponse, tags=["General"])
    def read_api_info(
        active_settings: Settings = Depends(get_settings),
    ) -> RootResponse:
        """Return application metadata under /api/v1 for unified-origin hosting."""
        return RootResponse(
            name=active_settings.app_name,
            version=active_settings.app_version,
            status="running",
            demo_mode=active_settings.demo_mode,
        )

    @application.get("/health", response_model=HealthResponse, tags=["Health"])
    def health_check(
        active_settings: Settings = Depends(get_settings),
    ) -> HealthResponse:
        """Return service health and API availability status."""
        return HealthResponse(
            status="healthy",
            api_status="operational",
            demo_mode=active_settings.demo_mode,
        )

    application.include_router(sessions_router)
    application.include_router(resumes_router)
    application.include_router(jobs_router)
    application.include_router(matching_router)
    application.include_router(improvements_router)

    return application


app: FastAPI = create_app()
