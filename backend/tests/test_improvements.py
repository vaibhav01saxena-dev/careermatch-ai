"""Automated tests for the Intelligent Resume Improvement Engine."""

from pathlib import Path
from typing import Any

import numpy as np
import pymupdf
import pytest
from fastapi.testclient import TestClient

from backend.app.api.matching import get_configured_semantic_matcher
from backend.app.core.config import Settings, get_settings
from backend.app.db.session import get_engine, get_session_factory
from backend.app.main import app
from backend.app.ml.resume_improver import analyze_and_improve_resume
from backend.app.ml.semantic_matcher import SemanticMatcher, SemanticModelLoadError
from backend.app.ml.skill_extractor import SkillExtractor
from backend.app.ml.skill_gap_analyzer import analyze_skill_gaps


def _build_pdf_bytes(text: str) -> bytes:
    doc = pymupdf.open()
    try:
        page = doc.new_page()
        page.insert_text((72, 72), text)
        return doc.tobytes()
    finally:
        doc.close()


class _StubEmbeddings:
    def encode(self, texts: list[str]) -> np.ndarray:
        return np.array([[0.8, 0.4] for _ in texts], dtype=float)


class _BrokenMatcher(SemanticMatcher):
    def _get_model(self) -> Any:
        raise SemanticModelLoadError("Simulated unavailability")


@pytest.fixture()
def imp_client(tmp_path: Path):
    db_path = tmp_path / "imp_test.db"
    settings = Settings(
        upload_dir=tmp_path / "uploads",
        database_url=f"sqlite:///{db_path.as_posix()}",
    )
    matcher = SemanticMatcher(model_name="stub")
    matcher._model = _StubEmbeddings()

    app.dependency_overrides[get_settings] = lambda: settings
    app.dependency_overrides[get_configured_semantic_matcher] = lambda: matcher
    try:
        with TestClient(app) as client:
            yield client, settings
    finally:
        app.dependency_overrides.clear()


def test_section_action_verb_quantifiable_and_quality_scoring() -> None:
    """Verify section detection, action verbs, quantifiable metrics, and 5-dimension scoring."""
    settings = Settings()
    extractor = SkillExtractor()
    strong_resume = """
    Jane Doe | jane@example.com | +1 555-123-4567 | linkedin.com/in/janedoe
    Summary
    Senior backend engineer specializing in Python and distributed APIs.
    Experience
    - Architected FastAPI microservices handling 50000 requests per day, reducing latency by 35%.
    - Automated pytest CI/CD pipelines across 4 repositories.
    Projects
    - Built CareerMatch AI using Python, PostgreSQL, and Docker.
    Education
    B.S. in Computer Science, State University
    Skills
    Python, FastAPI, PostgreSQL, Docker, Git
    """
    skills = extractor.extract_from_text(strong_resume)
    result = analyze_and_improve_resume(strong_resume, skills, settings)

    assert 0.0 <= result.overall_quality_score <= 100.0
    assert len(result.score_breakdown) == 5
    assert any("contact information" in s.lower() for s in result.strengths)
    assert any("action verbs" in s.lower() for s in result.strengths)
    assert any("quantifiable" in s.lower() for s in result.strengths)


def test_bullet_improvement_and_no_fabricated_metrics() -> None:
    """Verify weak bullets are rewritten with placeholders and never fabricate numbers."""
    settings = Settings()
    extractor = SkillExtractor()
    weak_resume = """
    John Smith
    Experience
    - Worked on backend APIs using Python and FastAPI.
    - Helped with database queries in PostgreSQL.
    """
    skills = extractor.extract_from_text(weak_resume)
    result = analyze_and_improve_resume(weak_resume, skills, settings)

    assert len(result.bullet_improvements) >= 2
    for b in result.bullet_improvements:
        assert b.uses_placeholder is True
        assert "[add measurable outcome" in b.suggested_bullet
        assert "35%" not in b.suggested_bullet


def test_job_specific_recommendations_roadmap_and_tfidf_fallback() -> None:
    """Verify job-specific recommendations, learning roadmap, and TF-IDF fallback."""
    settings = Settings()
    extractor = SkillExtractor()
    resume_text = "dev@example.com\nSkills\nPython, FastAPI.\nExperience\n- Worked on Python APIs."
    jd_text = (
        "Required: Python, FastAPI, and Kubernetes. "
        "Kubernetes is essential for container orchestration. "
        "Nice to have Redis."
    )
    resume_skills = extractor.extract_from_text(resume_text)
    job_skills = extractor.extract_from_text(jd_text)
    gap_report = analyze_skill_gaps(resume_skills, job_skills, jd_text, "Backend Engineer")

    result = analyze_and_improve_resume(
        resume_text=resume_text,
        resume_skills=resume_skills,
        settings=settings,
        job_description=jd_text,
        job_title="Backend Engineer",
        gap_report=gap_report,
        semantic_matcher=_BrokenMatcher("broken"),
    )

    assert result.scoring_method == "lexical_only"
    assert any("kubernetes" in r.problem.lower() for r in result.recommendations)
    roadmap_skills = [step.skill for step in result.learning_roadmap]
    assert "Kubernetes" in roadmap_skills
    assert "Redis" in roadmap_skills
    assert roadmap_skills.index("Kubernetes") < roadmap_skills.index("Redis")
    for step in result.learning_roadmap:
        assert "approx" in step.estimated_duration.lower()
        assert "http" not in step.learning_objective.lower()


def test_improvement_api_persistence_and_invalid_ids(imp_client) -> None:
    """Verify standalone and analysis-linked improvement endpoints + DB persistence."""
    client, _ = imp_client

    assert client.post("/api/v1/improvements/resume/missing").status_code == 404
    assert client.post("/api/v1/improvements/analysis/missing").status_code == 404
    assert client.get("/api/v1/improvements/missing").status_code == 404

    resume_text = (
        "jane@example.com | 555-222-3333\n"
        "Summary\nPython engineer.\n"
        "Experience\n- Worked on Python and FastAPI services.\n"
        "Skills\nPython, FastAPI, PostgreSQL"
    )
    doc_id = client.post(
        "/api/v1/resumes/upload",
        files={"file": ("jane.pdf", _build_pdf_bytes(resume_text), "application/pdf")},
    ).json()["document_id"]

    # Standalone resume improvement
    standalone_resp = client.post(f"/api/v1/improvements/resume/{doc_id}")
    assert standalone_resp.status_code == 200
    assert standalone_resp.json()["resume_id"] == doc_id

    # Job-specific improvement linked to analysis
    job_id = client.post(
        "/api/v1/jobs/analyze",
        json={
            "title": "Cloud Python Engineer",
            "description": "Required: Python, FastAPI, Docker, and Kubernetes.",
        },
    ).json()["job_id"]
    analysis_id = client.post(
        "/api/v1/matching/analyze",
        json={"document_id": doc_id, "job_id": job_id},
    ).json()["analysis_id"]

    gen_resp = client.post(f"/api/v1/improvements/analysis/{analysis_id}")
    assert gen_resp.status_code == 200
    report_id = gen_resp.json()["report_id"]
    assert gen_resp.json()["analysis_id"] == analysis_id
    assert len(gen_resp.json()["learning_roadmap"]) == 2

    # Simulate backend restart and verify report remains persisted
    get_session_factory.cache_clear()
    get_engine.cache_clear()

    by_id = client.get(f"/api/v1/improvements/{report_id}")
    assert by_id.status_code == 200
    assert by_id.json()["report_id"] == report_id

    by_analysis = client.get(f"/api/v1/improvements/analysis/{analysis_id}")
    assert by_analysis.status_code == 200
    assert by_analysis.json()["report_id"] == report_id
