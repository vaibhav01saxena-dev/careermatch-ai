"""Edge-case, NLP correctness, and cascading deletion regression tests."""

from pathlib import Path

import numpy as np
import pymupdf
import pytest
from fastapi.testclient import TestClient

from backend.app.api.matching import get_configured_semantic_matcher
from backend.app.core.config import Settings, get_settings
from backend.app.db.models import (
    MatchingAnalysis,
    Resume,
    ResumeImprovementReport,
    SkillGapItem,
)
from backend.app.db.session import get_session_factory
from backend.app.main import app
from backend.app.ml.resume_improver import _chunk_text, analyze_and_improve_resume
from backend.app.ml.semantic_matcher import SemanticMatcher
from backend.app.ml.skill_extractor import SkillExtractor


def _build_pdf_bytes(text: str) -> bytes:
    doc = pymupdf.open()
    try:
        page = doc.new_page()
        if text:
            page.insert_text((72, 72), text)
        return doc.tobytes()
    finally:
        doc.close()


class _StubEmbeddings:
    def encode(self, texts: list[str]) -> np.ndarray:
        return np.array([[0.9, 0.3] for _ in texts], dtype=float)


@pytest.fixture()
def edge_client(tmp_path: Path):
    db_path = tmp_path / "edge_test.db"
    upload_dir = tmp_path / "uploads"
    settings = Settings(
        upload_dir=upload_dir,
        database_url=f"sqlite:///{db_path.as_posix()}",
    )
    matcher = SemanticMatcher(model_name="stub")
    matcher._model = _StubEmbeddings()

    app.dependency_overrides[get_settings] = lambda: settings
    app.dependency_overrides[get_configured_semantic_matcher] = lambda: matcher
    try:
        with TestClient(app) as client:
            yield client, settings, upload_dir
    finally:
        app.dependency_overrides.clear()


def test_duplicate_resume_uploads_and_independent_deletion(edge_client) -> None:
    """Verify uploading the same PDF twice creates distinct records and deleting one preserves the other."""
    client, _, upload_dir = edge_client
    pdf_bytes = _build_pdf_bytes("Python, FastAPI, Docker engineer.")

    r1 = client.post(
        "/api/v1/resumes/upload",
        files={"file": ("cv.pdf", pdf_bytes, "application/pdf")},
    )
    r2 = client.post(
        "/api/v1/resumes/upload",
        files={"file": ("cv.pdf", pdf_bytes, "application/pdf")},
    )
    assert r1.status_code == 200
    assert r2.status_code == 200
    id1, id2 = r1.json()["document_id"], r2.json()["document_id"]
    assert id1 != id2
    assert (upload_dir / f"{id1}.pdf").exists()
    assert (upload_dir / f"{id2}.pdf").exists()

    assert client.delete(f"/api/v1/resumes/{id1}").status_code == 200
    assert not (upload_dir / f"{id1}.pdf").exists()
    assert (upload_dir / f"{id2}.pdf").exists()
    assert client.get(f"/api/v1/resumes/{id2}").status_code == 200


def test_resume_without_skills_or_experience_and_image_only_pdf(edge_client) -> None:
    """Verify resumes with no skills, no experience, or no text do not crash."""
    client, _, _ = edge_client

    # Image-only / blank PDF
    blank_id = client.post(
        "/api/v1/resumes/upload",
        files={"file": ("scanned.pdf", _build_pdf_bytes(""), "application/pdf")},
    ).json()["document_id"]
    imp_blank = client.post(f"/api/v1/improvements/resume/{blank_id}")
    assert imp_blank.status_code == 200
    assert imp_blank.json()["overall_quality_score"] < 40.0

    # Resume with no recognized skills and no experience section
    plain_id = client.post(
        "/api/v1/resumes/upload",
        files={
            "file": (
                "plain.pdf",
                _build_pdf_bytes("Alex Rivera\nEducation\nHigh School Diploma\nHobbies: Hiking"),
                "application/pdf",
            )
        },
    ).json()["document_id"]
    job_id = client.post(
        "/api/v1/jobs/analyze",
        json={"title": "Python Engineer", "description": "Required: Python, Docker."},
    ).json()["job_id"]
    match = client.post(
        "/api/v1/matching/analyze",
        json={"document_id": plain_id, "job_id": job_id},
    )
    assert match.status_code == 200
    assert match.json()["matching_skills"] == []
    assert match.json()["missing_skills"] == ["Docker", "Python"]


def test_long_document_chunking_and_numeric_preservation() -> None:
    """Verify long documents chunk without truncation and existing metrics are preserved."""
    long_text = " ".join(["Python FastAPI backend engineering"] * 120)  # 480 words
    chunks = _chunk_text(long_text, chunk_words=180, overlap_words=30)
    assert len(chunks) >= 3

    settings = Settings()
    extractor = SkillExtractor()
    resume_text = (
        "jane@example.com\n"
        "Experience\n"
        "- Worked on FastAPI endpoints, reducing p95 latency by 35%.\n"
    )
    skills = extractor.extract_from_text(resume_text)
    report = analyze_and_improve_resume(resume_text, skills, settings)
    assert len(report.bullet_improvements) >= 1
    first = report.bullet_improvements[0]
    assert "35%" in first.suggested_bullet
    assert first.uses_placeholder is False


def test_analysis_deletion_cascades_gaps_and_improvement_reports(edge_client) -> None:
    """Verify DELETE /api/v1/matching/{analysis_id} cascades to gaps and improvements."""
    client, settings, _ = edge_client

    doc_id = client.post(
        "/api/v1/resumes/upload",
        files={"file": ("cv.pdf", _build_pdf_bytes("Python FastAPI"), "application/pdf")},
    ).json()["document_id"]
    job_id = client.post(
        "/api/v1/jobs/analyze",
        json={"title": "Dev", "description": "Python FastAPI Kubernetes"},
    ).json()["job_id"]
    aid = client.post(
        "/api/v1/matching/analyze",
        json={"document_id": doc_id, "job_id": job_id},
    ).json()["analysis_id"]
    rid = client.post(f"/api/v1/improvements/analysis/{aid}").json()["report_id"]

    del_resp = client.delete(f"/api/v1/matching/{aid}")
    assert del_resp.status_code == 200
    assert client.get(f"/api/v1/matching/{aid}").status_code == 404
    assert client.get(f"/api/v1/improvements/{rid}").status_code == 404
    # Resume itself remains intact
    assert client.get(f"/api/v1/resumes/{doc_id}").status_code == 200

    session = get_session_factory(settings.database_url)()
    try:
        assert session.query(Resume).count() == 1
        assert session.query(MatchingAnalysis).count() == 0
        assert session.query(SkillGapItem).count() == 0
        assert session.query(ResumeImprovementReport).count() == 0
    finally:
        session.close()
