"""Automated tests for Job Description Analysis and Resume-to-Job Matching."""

from pathlib import Path
from typing import Any

import numpy as np
import pymupdf
import pytest
from fastapi.testclient import TestClient

from backend.app.api.matching import get_configured_semantic_matcher
from backend.app.core.config import Settings, get_settings
from backend.app.main import app
from backend.app.ml.matching_engine import combine_scores
from backend.app.ml.semantic_matcher import SemanticMatcher, SemanticModelLoadError
from backend.app.ml.tfidf_matcher import compute_tfidf_similarity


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


class _FakeEmbeddingModel:
    """Deterministic embedding stub for fast unit tests."""

    def encode(self, texts: list[str]) -> np.ndarray:
        vectors: list[list[float]] = []
        for text in texts:
            lower = text.lower()
            if "python" in lower and "fastapi" in lower and "docker" in lower:
                vectors.append([1.0, 0.0, 0.0])
            elif "python" in lower or "backend" in lower:
                vectors.append([0.7, 0.7, 0.0])
            elif "bakery" in lower or "pastry" in lower:
                vectors.append([-0.5, 0.0, 0.86])
            else:
                vectors.append([0.0, 0.0, 1.0])
        return np.array(vectors, dtype=float)


class _BrokenModelMatcher(SemanticMatcher):
    """SemanticMatcher stub simulating model download/load failure."""

    def _get_model(self) -> Any:
        raise SemanticModelLoadError("Simulated download failure.")


@pytest.fixture()
def deterministic_matcher() -> SemanticMatcher:
    """Return a SemanticMatcher backed by a deterministic in-memory model."""
    matcher = SemanticMatcher(model_name="stub-model")
    matcher._model = _FakeEmbeddingModel()
    return matcher


@pytest.fixture()
def api_client(tmp_path: Path, deterministic_matcher: SemanticMatcher):
    """Provide a TestClient with isolated storage and deterministic semantic matcher."""
    custom_settings = Settings(
        upload_dir=tmp_path / "uploads",
        jobs_dir=tmp_path / "jobs",
        database_url=f"sqlite:///{(tmp_path / 'test.db').as_posix()}",
        max_job_description_length=5000,
    )
    app.dependency_overrides[get_settings] = lambda: custom_settings
    app.dependency_overrides[get_configured_semantic_matcher] = (
        lambda: deterministic_matcher
    )
    try:
        with TestClient(app) as client:
            yield client
    finally:
        app.dependency_overrides.clear()


def test_tfidf_identical_unrelated_partial_and_empty() -> None:
    """Verify TF-IDF similarity for identical, unrelated, partial, and empty texts."""
    text = "Python FastAPI Docker PostgreSQL Machine Learning engineer"
    assert compute_tfidf_similarity(text, text) == 100.0

    unrelated = "Organic bakery pastry chef sourdough bread oven"
    assert compute_tfidf_similarity(text, unrelated) == 0.0

    partial = "Python backend developer using Django and MySQL"
    partial_score = compute_tfidf_similarity(text, partial)
    assert 0.0 < partial_score < 100.0

    assert compute_tfidf_similarity("", text) == 0.0
    assert compute_tfidf_similarity(text, "   ") == 0.0


def test_semantic_matcher_unit_and_score_boundaries(
    deterministic_matcher: SemanticMatcher,
) -> None:
    """Verify semantic similarity bounds, clamping, and empty handling."""
    identical_text = "Python FastAPI Docker engineer"
    assert (
        deterministic_matcher.compute_similarity(identical_text, identical_text)
        == 100.0
    )

    partial_score = deterministic_matcher.compute_similarity(
        "Python FastAPI Docker engineer",
        "Backend Python developer",
    )
    assert 0.0 < partial_score < 100.0

    # Negative cosine similarity should be clamped to 0.0
    unrelated_score = deterministic_matcher.compute_similarity(
        "Python FastAPI Docker engineer",
        "Bakery pastry chef",
    )
    assert unrelated_score == 0.0
    assert deterministic_matcher.compute_similarity("", identical_text) == 0.0


def test_combine_scores_configurable_weights() -> None:
    """Verify weighted score combination and weight validation."""
    assert combine_scores(80.0, 90.0, tfidf_weight=0.4, semantic_weight=0.6) == 86.0
    assert combine_scores(100.0, 0.0, tfidf_weight=0.25, semantic_weight=0.75) == 25.0
    # Unnormalized weights are normalized safely
    assert combine_scores(50.0, 100.0, tfidf_weight=2.0, semantic_weight=2.0) == 75.0

    with pytest.raises(ValueError):
        combine_scores(50.0, 50.0, tfidf_weight=-0.1, semantic_weight=0.5)
    with pytest.raises(ValueError):
        combine_scores(50.0, 50.0, tfidf_weight=0.0, semantic_weight=0.0)


def test_job_analyze_validation_and_success(api_client: TestClient) -> None:
    """Verify POST /api/v1/jobs/analyze validates inputs and extracts skills."""
    empty_resp = api_client.post(
        "/api/v1/jobs/analyze",
        json={"title": "ML Engineer", "description": "   "},
    )
    assert empty_resp.status_code == 400

    too_large_resp = api_client.post(
        "/api/v1/jobs/analyze",
        json={"title": "ML Engineer", "description": "x" * 5001},
    )
    assert too_large_resp.status_code == 400

    valid_resp = api_client.post(
        "/api/v1/jobs/analyze",
        json={
            "title": "Senior Backend Engineer",
            "company": "Acme AI",
            "description": "Looking for Python, FastAPI, Docker, and Kubernetes skills.",
        },
    )
    assert valid_resp.status_code == 200
    data = valid_resp.json()
    assert data["title"] == "Senior Backend Engineer"
    assert data["company"] == "Acme AI"
    assert data["status"] == "analyzed"
    skill_names = {s["name"] for s in data["extracted_skills"]}
    assert skill_names == {"Python", "FastAPI", "Docker", "Kubernetes"}


def test_matching_analyze_end_to_end_with_missing_skills(api_client: TestClient) -> None:
    """Verify end-to-end resume upload -> job analyze -> matching analyze."""
    pdf_bytes = _build_pdf_bytes("Python FastAPI Docker developer with PostgreSQL.")
    upload_resp = api_client.post(
        "/api/v1/resumes/upload",
        files={"file": ("resume.pdf", pdf_bytes, "application/pdf")},
    )
    assert upload_resp.status_code == 200
    doc_id = upload_resp.json()["document_id"]

    job_resp = api_client.post(
        "/api/v1/jobs/analyze",
        json={
            "title": "Backend & Cloud Engineer",
            "description": "Python FastAPI Docker Kubernetes and AWS required.",
        },
    )
    assert job_resp.status_code == 200
    job_id = job_resp.json()["job_id"]

    match_resp = api_client.post(
        "/api/v1/matching/analyze",
        json={"document_id": doc_id, "job_id": job_id},
    )
    assert match_resp.status_code == 200
    data = match_resp.json()
    assert data["document_id"] == doc_id
    assert data["job_id"] == job_id
    assert data["status"] == "completed"
    assert 0.0 <= data["tfidf_score"] <= 100.0
    assert 0.0 <= data["semantic_score"] <= 100.0
    assert 0.0 <= data["combined_score"] <= 100.0
    assert data["matching_skills"] == ["Docker", "FastAPI", "Python"]
    assert data["missing_skills"] == ["AWS", "Kubernetes"]


def test_matching_invalid_ids_return_404(api_client: TestClient) -> None:
    """Verify 404 is returned for unknown document_id or job_id."""
    job_resp = api_client.post(
        "/api/v1/jobs/analyze",
        json={"title": "Engineer", "description": "Python developer"},
    )
    job_id = job_resp.json()["job_id"]

    missing_doc = api_client.post(
        "/api/v1/matching/analyze",
        json={"document_id": "nonexistent_doc", "job_id": job_id},
    )
    assert missing_doc.status_code == 404

    pdf_bytes = _build_pdf_bytes("Python developer")
    doc_id = api_client.post(
        "/api/v1/resumes/upload",
        files={"file": ("cv.pdf", pdf_bytes, "application/pdf")},
    ).json()["document_id"]

    missing_job = api_client.post(
        "/api/v1/matching/analyze",
        json={"document_id": doc_id, "job_id": "nonexistent_job"},
    )
    assert missing_job.status_code == 404


def test_matching_model_loading_failure_falls_back_to_lexical_only(
    tmp_path: Path,
) -> None:
    """Verify model load failure gracefully falls back to TF-IDF lexical-only scoring."""
    custom_settings = Settings(
        upload_dir=tmp_path / "uploads",
        jobs_dir=tmp_path / "jobs",
        analyses_dir=tmp_path / "analyses",
        database_url=f"sqlite:///{(tmp_path / 'test.db').as_posix()}",
    )
    app.dependency_overrides[get_settings] = lambda: custom_settings
    app.dependency_overrides[get_configured_semantic_matcher] = (
        lambda: _BrokenModelMatcher("broken-model")
    )
    try:
        with TestClient(app) as client:
            status_resp = client.get("/api/v1/matching/model-status")
            assert status_resp.status_code == 200
            assert status_resp.json()["ready"] is False
            assert status_resp.json()["semantic_available"] is False

            pdf_bytes = _build_pdf_bytes("Python FastAPI developer")
            doc_id = client.post(
                "/api/v1/resumes/upload",
                files={"file": ("cv.pdf", pdf_bytes, "application/pdf")},
            ).json()["document_id"]

            job_id = client.post(
                "/api/v1/jobs/analyze",
                json={"title": "Dev", "description": "Python FastAPI Docker"},
            ).json()["job_id"]

            resp = client.post(
                "/api/v1/matching/analyze",
                json={"document_id": doc_id, "job_id": job_id},
            )
            assert resp.status_code == 200
            data = resp.json()
            assert data["scoring_method"] == "lexical_only"
            assert data["semantic_available"] is False
            assert data["semantic_score"] is None
            assert data["combined_score"] == data["tfidf_score"]
            assert data["fallback_warning"] is not None
            assert data["matching_skills"] == ["FastAPI", "Python"]
            assert data["missing_skills"] == ["Docker"]

            # Skill gap analysis still works in fallback mode.
            gap_resp = client.get(f"/api/v1/matching/{data['analysis_id']}/skill-gaps")
            assert gap_resp.status_code == 200
            assert gap_resp.json()["missing_skills"] == ["Docker"]
    finally:
        app.dependency_overrides.clear()


def test_real_model_readiness_and_embeddings_integration(tmp_path: Path) -> None:
    """Verify real cached all-MiniLM-L6-v2 initialization, embeddings, and readiness endpoint."""
    settings = Settings(
        upload_dir=tmp_path / "uploads",
        jobs_dir=tmp_path / "jobs",
        analyses_dir=tmp_path / "analyses",
        database_url=f"sqlite:///{(tmp_path / 'test.db').as_posix()}",
    )
    matcher = SemanticMatcher(
        model_name=settings.embedding_model_name,
        local_model_path=settings.embedding_local_path,
        model_cache_dir=settings.model_cache_dir,
        device=settings.embedding_device,
    )
    readiness = matcher.check_readiness()
    assert readiness.ready is True
    assert readiness.semantic_available is True
    assert readiness.cached_locally is True

    embeddings = matcher.encode_texts(
        [
            "Experienced Python and FastAPI backend engineer.",
            "Looking for a backend software developer skilled in Python APIs.",
        ]
    )
    assert embeddings.shape == (2, 384)

    identical = matcher.compute_similarity(
        "Experienced Python and FastAPI backend engineer.",
        "Experienced Python and FastAPI backend engineer.",
    )
    related = matcher.compute_similarity(
        "Experienced Python and FastAPI backend engineer.",
        "Looking for a backend software developer skilled in Python APIs.",
    )
    unrelated = matcher.compute_similarity(
        "Experienced Python and FastAPI backend engineer.",
        "Pastry chef specializing in French croissants and artisan bread.",
    )
    assert identical >= 99.0
    assert related > unrelated

    # Verify readiness endpoint with default configured matcher.
    app.dependency_overrides[get_settings] = lambda: settings
    try:
        with TestClient(app) as client:
            resp = client.get("/api/v1/matching/model-status")
            assert resp.status_code == 200
            assert resp.json()["ready"] is True
            assert resp.json()["semantic_available"] is True
    finally:
        app.dependency_overrides.clear()
