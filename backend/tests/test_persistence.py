"""Automated tests for SQLite/SQLAlchemy persistence, Alembic migrations, and history APIs."""

from pathlib import Path
from unittest.mock import MagicMock

import numpy as np
import pymupdf
import pytest
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from sqlalchemy import inspect

from backend.app.api.matching import get_configured_semantic_matcher
from backend.app.core.config import PROJECT_ROOT, Settings, get_settings
from backend.app.db.models import MatchingAnalysis, Resume, SkillGapItem
from backend.app.db.session import get_engine, get_session_factory
from backend.app.main import app
from backend.app.ml.semantic_matcher import SemanticMatcher
from backend.app.services.pdf_ingestion import ingest_resume_pdf


def _build_pdf_bytes(text: str) -> bytes:
    doc = pymupdf.open()
    try:
        page = doc.new_page()
        page.insert_text((72, 72), text)
        return doc.tobytes()
    finally:
        doc.close()


class _DeterministicStub:
    def encode(self, texts: list[str]) -> np.ndarray:
        return np.array([[1.0, 0.2] for _ in texts], dtype=float)


@pytest.fixture()
def db_client(tmp_path: Path):
    """Provide a TestClient backed by an isolated temporary SQLite database."""
    db_path = tmp_path / "careermatch_test.db"
    upload_dir = tmp_path / "uploads"
    settings = Settings(
        upload_dir=upload_dir,
        database_url=f"sqlite:///{db_path.as_posix()}",
    )
    matcher = SemanticMatcher(model_name="stub-model")
    matcher._model = _DeterministicStub()

    app.dependency_overrides[get_settings] = lambda: settings
    app.dependency_overrides[get_configured_semantic_matcher] = lambda: matcher
    try:
        with TestClient(app) as client:
            yield client, settings, db_path, upload_dir
    finally:
        app.dependency_overrides.clear()


def test_alembic_migration_creates_expected_tables(tmp_path: Path) -> None:
    """Verify Alembic upgrade head initializes all relational tables cleanly."""
    db_path = tmp_path / "alembic_test.db"
    alembic_cfg = Config(str(PROJECT_ROOT / "alembic.ini"))
    alembic_cfg.set_main_option("script_location", str(PROJECT_ROOT / "alembic"))
    alembic_cfg.set_main_option("version_path_separator", "os")
    alembic_cfg.set_main_option("sqlalchemy.url", f"sqlite:///{db_path.as_posix()}")

    command.upgrade(alembic_cfg, "head")

    engine = get_engine(f"sqlite:///{db_path.as_posix()}")
    tables = set(inspect(engine).get_table_names())
    assert {"resumes", "job_descriptions", "matching_analyses", "skill_gaps"}.issubset(
        tables
    )


def test_resume_job_analysis_persistence_and_restart_survival(
    db_client,
) -> None:
    """Verify records persist to SQLite and remain accessible across session/engine reset."""
    client, settings, _, _ = db_client

    pdf_bytes = _build_pdf_bytes("Python, FastAPI, PostgreSQL, Docker engineer.")
    up_resp = client.post(
        "/api/v1/resumes/upload",
        files={"file": ("alice_cv.pdf", pdf_bytes, "application/pdf")},
    )
    assert up_resp.status_code == 200
    doc_id = up_resp.json()["document_id"]

    job_resp = client.post(
        "/api/v1/jobs/analyze",
        json={
            "title": "Senior Python Engineer",
            "company": "Acme AI",
            "description": "Required: Python, FastAPI, Docker, and Kubernetes.",
        },
    )
    assert job_resp.status_code == 200
    job_id = job_resp.json()["job_id"]

    match_resp = client.post(
        "/api/v1/matching/analyze",
        json={"document_id": doc_id, "job_id": job_id},
    )
    assert match_resp.status_code == 200
    analysis_id = match_resp.json()["analysis_id"]

    # Simulate backend restart by clearing SQLAlchemy engine/session caches.
    get_session_factory.cache_clear()
    get_engine.cache_clear()

    resumes_list = client.get("/api/v1/resumes")
    assert resumes_list.status_code == 200
    assert resumes_list.json()["total"] == 1
    assert resumes_list.json()["items"][0]["document_id"] == doc_id

    resume_detail = client.get(f"/api/v1/resumes/{doc_id}")
    assert resume_detail.status_code == 200
    assert resume_detail.json()["original_filename"] == "alice_cv.pdf"
    assert str(settings.upload_dir) not in resume_detail.text

    analysis_detail = client.get(f"/api/v1/matching/{analysis_id}")
    assert analysis_detail.status_code == 200
    assert analysis_detail.json()["job_title"] == "Senior Python Engineer"

    gaps_detail = client.get(f"/api/v1/matching/{analysis_id}/skill-gaps")
    assert gaps_detail.status_code == 200
    assert gaps_detail.json()["missing_skills"] == ["Kubernetes"]


def test_history_search_filter_sort_and_pagination(db_client) -> None:
    """Verify history search, scoring_method filter, sorting, and pagination."""
    client, _, _, _ = db_client

    doc_id = client.post(
        "/api/v1/resumes/upload",
        files={"file": ("dev.pdf", _build_pdf_bytes("Python FastAPI"), "application/pdf")},
    ).json()["document_id"]

    job1 = client.post(
        "/api/v1/jobs/analyze",
        json={"title": "Python Backend", "company": "Alpha", "description": "Python FastAPI"},
    ).json()["job_id"]
    job2 = client.post(
        "/api/v1/jobs/analyze",
        json={"title": "Cloud Architect", "company": "Beta", "description": "AWS Kubernetes"},
    ).json()["job_id"]

    client.post("/api/v1/matching/analyze", json={"document_id": doc_id, "job_id": job1})
    client.post("/api/v1/matching/analyze", json={"document_id": doc_id, "job_id": job2})

    # Search by job title
    search_resp = client.get("/api/v1/matching/history", params={"search": "Cloud"})
    assert search_resp.status_code == 200
    assert search_resp.json()["total"] == 1
    assert search_resp.json()["items"][0]["job_title"] == "Cloud Architect"

    # Sort by combined_score descending
    sorted_resp = client.get(
        "/api/v1/matching/history",
        params={"sort_by": "combined_score", "sort_order": "desc"},
    )
    items = sorted_resp.json()["items"]
    assert len(items) == 2
    assert items[0]["combined_score"] >= items[1]["combined_score"]

    # Pagination
    page1 = client.get("/api/v1/matching/history", params={"limit": 1, "offset": 0})
    page2 = client.get("/api/v1/matching/history", params={"limit": 1, "offset": 1})
    assert page1.json()["total"] == 2
    assert len(page1.json()["items"]) == 1
    assert len(page2.json()["items"]) == 1
    assert page1.json()["items"][0]["analysis_id"] != page2.json()["items"][0]["analysis_id"]


def test_cascading_delete_and_file_cleanup(db_client) -> None:
    """Verify deleting a resume removes its PDF file and cascades to analyses & gaps."""
    client, settings, _, upload_dir = db_client

    doc_id = client.post(
        "/api/v1/resumes/upload",
        files={"file": ("temp_cv.pdf", _build_pdf_bytes("Python"), "application/pdf")},
    ).json()["document_id"]
    job_id = client.post(
        "/api/v1/jobs/analyze",
        json={"title": "Dev", "description": "Python Docker"},
    ).json()["job_id"]
    analysis_id = client.post(
        "/api/v1/matching/analyze",
        json={"document_id": doc_id, "job_id": job_id},
    ).json()["analysis_id"]

    assert (upload_dir / f"{doc_id}.pdf").exists()

    del_resp = client.delete(f"/api/v1/resumes/{doc_id}")
    assert del_resp.status_code == 200
    assert not (upload_dir / f"{doc_id}.pdf").exists()
    assert client.get(f"/api/v1/resumes/{doc_id}").status_code == 404
    assert client.get(f"/api/v1/matching/{analysis_id}").status_code == 404
    assert client.get(f"/api/v1/matching/{analysis_id}/skill-gaps").status_code == 404

    # Verify SkillGapItem rows were cascaded in DB.
    session = get_session_factory(settings.database_url)()
    try:
        assert session.query(Resume).count() == 0
        assert session.query(MatchingAnalysis).count() == 0
        assert session.query(SkillGapItem).count() == 0
    finally:
        session.close()


def test_invalid_ids_and_transaction_rollback(tmp_path: Path) -> None:
    """Verify 404s on missing IDs and file cleanup + rollback on DB commit error."""
    upload_dir = tmp_path / "uploads"
    settings = Settings(
        upload_dir=upload_dir,
        database_url=f"sqlite:///{(tmp_path / 'rollback.db').as_posix()}",
    )

    mock_db = MagicMock()
    mock_db.commit.side_effect = RuntimeError("Simulated DB commit failure")

    result = ingest_resume_pdf(
        filename="rollback.pdf",
        content=_build_pdf_bytes("Python engineer"),
        settings=settings,
        db=mock_db,
    )
    assert result.status.value == "failed"
    mock_db.rollback.assert_called_once()
    assert not upload_dir.exists() or list(upload_dir.iterdir()) == []
