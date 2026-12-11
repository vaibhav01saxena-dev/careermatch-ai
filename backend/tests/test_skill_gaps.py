"""Automated tests for the Skill Gap Analysis and Recommendation Engine."""

from pathlib import Path

import numpy as np
import pymupdf
import pytest
from fastapi.testclient import TestClient

from backend.app.api.matching import get_configured_semantic_matcher
from backend.app.core.config import Settings, get_settings
from backend.app.main import app
from backend.app.ml.semantic_matcher import SemanticMatcher
from backend.app.ml.skill_extractor import SkillExtractor
from backend.app.ml.skill_gap_analyzer import (
    SKILL_GAP_CATEGORIES,
    SkillPriority,
    analyze_skill_gaps,
)


def _build_pdf_bytes(text: str) -> bytes:
    """Create a single-page in-memory PDF with the provided text."""
    doc = pymupdf.open()
    try:
        page = doc.new_page()
        if text:
            page.insert_text((72, 72), text)
        return doc.tobytes()
    finally:
        doc.close()


class _StubEmbeddingModel:
    """Deterministic embedding stub for API integration tests."""

    def encode(self, texts: list[str]) -> np.ndarray:
        return np.array([[1.0, 0.5] for _ in texts], dtype=float)


@pytest.fixture()
def extractor() -> SkillExtractor:
    """Return a SkillExtractor instance."""
    return SkillExtractor()


@pytest.fixture()
def api_client(tmp_path: Path):
    """Provide a TestClient with isolated storage and deterministic embeddings."""
    matcher = SemanticMatcher(model_name="stub-model")
    matcher._model = _StubEmbeddingModel()
    custom_settings = Settings(
        upload_dir=tmp_path / "uploads",
        jobs_dir=tmp_path / "jobs",
        analyses_dir=tmp_path / "analyses",
        database_url=f"sqlite:///{(tmp_path / 'test.db').as_posix()}",
    )
    app.dependency_overrides[get_settings] = lambda: custom_settings
    app.dependency_overrides[get_configured_semantic_matcher] = lambda: matcher
    try:
        with TestClient(app) as client:
            yield client
    finally:
        app.dependency_overrides.clear()


def test_all_skills_matching(extractor: SkillExtractor) -> None:
    """Verify 100% skill match produces no missing skills and positive alignment guidance."""
    resume_skills = extractor.extract_from_text("Python, FastAPI, PostgreSQL, Docker.")
    jd_text = "Looking for Python, FastAPI, PostgreSQL, and Docker."
    job_skills = extractor.extract_from_text(jd_text)

    report = analyze_skill_gaps(resume_skills, job_skills, jd_text, "Backend Engineer")

    assert report.matching_skills == ["Docker", "FastAPI", "PostgreSQL", "Python"]
    assert report.missing_skills == []
    assert report.additional_skills == []
    assert report.learning_suggestions == []
    assert any("strong skill coverage" in r.lower() for r in report.recommendations)


def test_no_skills_matching(extractor: SkillExtractor) -> None:
    """Verify zero overlap places all job skills in missing and resume skills in additional."""
    resume_skills = extractor.extract_from_text("Java, MySQL, React.")
    jd_text = "Required: Python, PyTorch, and AWS."
    job_skills = extractor.extract_from_text(jd_text)

    report = analyze_skill_gaps(resume_skills, job_skills, jd_text, "ML Engineer")

    assert report.matching_skills == []
    assert report.missing_skills == ["AWS", "PyTorch", "Python"]
    assert report.additional_skills == ["Java", "MySQL", "React"]
    assert len(report.learning_suggestions) == 3


def test_partial_skill_matching_and_duplicate_skills(extractor: SkillExtractor) -> None:
    """Verify partial matches via taxonomy families and duplicate skill deduplication."""
    resume_skills = extractor.extract_from_text("Python, python3, FastAPI, AWS, MySQL.")
    jd_text = "Python, Django, Azure, PostgreSQL."
    job_skills = extractor.extract_from_text(jd_text)

    report = analyze_skill_gaps(resume_skills, job_skills, jd_text, "Platform Engineer")

    assert report.matching_skills == ["Python"]
    assert report.missing_skills == ["Azure", "Django", "PostgreSQL"]
    assert report.additional_skills == ["AWS", "FastAPI", "MySQL"]

    partial_pairs = {(p.required_skill, p.related_resume_skill) for p in report.partial_matches}
    assert ("Django", "FastAPI") in partial_pairs
    assert ("Azure", "AWS") in partial_pairs
    assert ("PostgreSQL", "MySQL") in partial_pairs


def test_skill_categorization_buckets(extractor: SkillExtractor) -> None:
    """Verify skills are grouped into the six standard categories."""
    resume_skills = extractor.extract_from_text("Python, React, PostgreSQL, AWS, Communication.")
    jd_text = "TypeScript, PyTorch, Docker, Redis, Leadership."
    job_skills = extractor.extract_from_text(jd_text)

    report = analyze_skill_gaps(resume_skills, job_skills, jd_text, "Fullstack AI")

    assert tuple(report.categorized_skills.keys()) == SKILL_GAP_CATEGORIES
    assert "Python" in report.categorized_skills["Programming Languages"]["additional"]
    assert "TypeScript" in report.categorized_skills["Programming Languages"]["missing"]
    assert "React" in report.categorized_skills["Web Development"]["additional"]
    assert "PyTorch" in report.categorized_skills["AI / Machine Learning"]["missing"]
    assert "PostgreSQL" in report.categorized_skills["Databases"]["additional"]
    assert "Redis" in report.categorized_skills["Databases"]["missing"]
    assert "Docker" in report.categorized_skills["Cloud / DevOps"]["missing"]
    assert "AWS" in report.categorized_skills["Cloud / DevOps"]["additional"]
    assert "Communication" in report.categorized_skills["Professional Skills"]["additional"]
    assert "Leadership" in report.categorized_skills["Professional Skills"]["missing"]


def test_priority_classification_and_learning_suggestions(
    extractor: SkillExtractor,
) -> None:
    """Verify High, Medium, and Low priority classification and learning suggestion fields."""
    resume_skills = extractor.extract_from_text("Python.")
    jd_text = (
        "Must have strong Kubernetes skills. Kubernetes is used daily. "
        "Experience with Redis. "
        "Nice to have familiarity with Terraform or Leadership."
    )
    job_skills = extractor.extract_from_text(jd_text)

    report = analyze_skill_gaps(resume_skills, job_skills, jd_text, "Backend Engineer")

    assert "Kubernetes" in report.priority_classification[SkillPriority.HIGH.value]
    assert "Redis" in report.priority_classification[SkillPriority.MEDIUM.value]
    assert "Leadership" in report.priority_classification[SkillPriority.LOW.value]

    suggestions_by_skill = {s.skill: s for s in report.learning_suggestions}
    assert set(suggestions_by_skill.keys()) == {"Kubernetes", "Redis", "Leadership"}
    for suggestion in report.learning_suggestions:
        assert suggestion.why_it_matters
        assert suggestion.suggested_topic
        assert suggestion.suggested_project
        assert "http" not in suggestion.suggested_topic.lower()


def test_empty_job_description_skills(extractor: SkillExtractor) -> None:
    """Verify graceful handling when job description has no recognized skills."""
    resume_skills = extractor.extract_from_text("Python, FastAPI.")
    report = analyze_skill_gaps(resume_skills, [], "Generalist role.", "Generalist")

    assert report.matching_skills == []
    assert report.missing_skills == []
    assert report.additional_skills == ["FastAPI", "Python"]
    assert report.learning_suggestions == []
    assert len(report.recommendations) == 1
    assert "no recognized skills" in report.recommendations[0].lower()


def test_api_skill_gaps_endpoint_and_invalid_analysis_id(
    api_client: TestClient,
) -> None:
    """Verify GET /api/v1/matching/{analysis_id}/skill-gaps and 404 handling."""
    pdf_bytes = _build_pdf_bytes("Python, FastAPI, MySQL, AWS developer.")
    doc_id = api_client.post(
        "/api/v1/resumes/upload",
        files={"file": ("resume.pdf", pdf_bytes, "application/pdf")},
    ).json()["document_id"]

    job_id = api_client.post(
        "/api/v1/jobs/analyze",
        json={
            "title": "Senior Python & Cloud Engineer",
            "description": (
                "Required: Python and FastAPI. "
                "Must have Docker and Docker compose experience. "
                "PostgreSQL experience. Nice to have Leadership."
            ),
        },
    ).json()["job_id"]

    match_resp = api_client.post(
        "/api/v1/matching/analyze",
        json={"document_id": doc_id, "job_id": job_id},
    )
    assert match_resp.status_code == 200
    analysis_id = match_resp.json()["analysis_id"]

    gap_resp = api_client.get(f"/api/v1/matching/{analysis_id}/skill-gaps")
    assert gap_resp.status_code == 200
    data = gap_resp.json()

    assert data["analysis_id"] == analysis_id
    assert data["document_id"] == doc_id
    assert data["job_id"] == job_id
    assert data["status"] == "completed"
    assert data["matching_skills"] == ["FastAPI", "Python"]
    assert data["missing_skills"] == ["Docker", "Leadership", "PostgreSQL"]
    assert data["additional_skills"] == ["AWS", "MySQL"]
    assert "Docker" in data["priority_classification"]["High Priority"]
    assert "PostgreSQL" in data["priority_classification"]["Medium Priority"]
    assert "Leadership" in data["priority_classification"]["Low Priority"]
    assert len(data["learning_suggestions"]) == 3
    assert len(data["recommendations"]) >= 1

    not_found_resp = api_client.get("/api/v1/matching/nonexistent_id/skill-gaps")
    assert not_found_resp.status_code == 404
    assert "not found" in not_found_resp.json()["detail"].lower()
