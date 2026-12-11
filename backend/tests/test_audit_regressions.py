"""Regression tests for all technical and visual audit fixes."""

from pathlib import Path
from unittest.mock import patch

import pymupdf
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from backend.app.core.config import Settings, get_settings
from backend.app.db.session import get_db, get_engine, get_session_factory, init_db
from backend.app.main import app
from backend.app.ml.resume_improver import (
    _compute_chunked_relevance,
    _rewrite_weak_bullet,
    analyze_and_improve_resume,
)
from backend.app.ml.semantic_matcher import SemanticMatcher, get_semantic_matcher
from backend.app.ml.skill_extractor import SkillContext, SkillExtractor
from backend.app.ml.skill_gap_analyzer import SkillPriority, analyze_skill_gaps
from backend.app.ml.tfidf_matcher import compute_tfidf_similarity, tokenize_technical
from backend.app.services.job_service import JobAnalyzeRequest, analyze_and_store_job
from backend.app.services.matching_service import MatchAnalyzeRequest, analyze_resume_job_match
from backend.app.services.pdf_ingestion import extract_text_from_pdf_bytes


def _make_pdf_bytes(lines: list[str]) -> bytes:
    doc = pymupdf.open()
    page = doc.new_page()
    y = 72
    for line in lines:
        page.insert_text((72, y), line, fontsize=11)
        y += 16
    data = doc.tobytes()
    doc.close()
    return data


def _setup_isolated_env(tmp_path: Path) -> tuple[Settings, Session]:
    db_path = tmp_path / "audit_test.db"
    db_url = f"sqlite:///{db_path.as_posix()}"
    get_engine.cache_clear()
    get_session_factory.cache_clear()
    init_db(db_url)
    session_factory = get_session_factory(db_url)
    db = session_factory()
    settings = Settings(
        database_url=db_url,
        upload_dir=tmp_path / "uploads",
        jobs_dir=tmp_path / "jobs",
        analyses_dir=tmp_path / "analyses",
    )
    return settings, db


def test_tfidf_technical_tokens_distinguish_cpp_csharp_and_dotnet() -> None:
    """C++, C#, C, .NET, Java, JavaScript, and Node.js must not collide."""
    tokens = tokenize_technical("Experienced in C++, C#, C, .NET, Java, JavaScript, and Node.js.")
    assert "c++" in tokens
    assert "c#" in tokens
    assert "c" in tokens
    assert ".net" in tokens
    assert "java" in tokens
    assert "javascript" in tokens
    assert "node.js" in tokens

    cpp_vs_csharp = compute_tfidf_similarity("C++ systems developer", "C# backend developer")
    assert cpp_vs_csharp < 50.0

    dotnet_match = compute_tfidf_similarity("Enterprise .NET engineer", "Seeking .NET developer")
    dotnet_vs_java = compute_tfidf_similarity("Enterprise .NET engineer", "Seeking Java developer")
    assert dotnet_match > dotnet_vs_java


def test_long_document_semantic_coverage_includes_late_qualifications() -> None:
    """Qualifications appearing past token 256 must influence the semantic score."""
    settings = get_settings()
    matcher = get_semantic_matcher(
        model_name=settings.embedding_model_name,
        local_model_path=str(settings.embedding_local_path),
        model_cache_dir=str(settings.model_cache_dir),
        device=settings.embedding_device,
    )
    status = matcher.check_readiness()
    assert status.ready is True

    # > 350 words of unrelated culinary/hospitality filler (exceeds 256-token window)
    filler = " ".join(
        ["Managed restaurant inventory schedules, pastry ovens, and dining reservations."] * 45
    )
    late_skills = (
        "Senior Python backend engineer experienced with FastAPI, PostgreSQL, "
        "Docker containers, Kubernetes orchestration, and distributed microservices."
    )
    jd = (
        "Looking for a Senior Python Backend Engineer skilled in FastAPI, "
        "PostgreSQL, Docker, and Kubernetes microservices."
    )

    score_without_late = matcher.compute_similarity(filler, jd)
    score_with_late = matcher.compute_similarity(f"{filler}\n\n{late_skills}", jd)
    assert score_with_late > score_without_late + 5.0


def test_inference_time_failure_falls_back_to_lexical_only(tmp_path: Path) -> None:
    """Runtime inference failure during matching must fall back gracefully to TF-IDF."""
    settings, db = _setup_isolated_env(tmp_path)
    try:
        pdf_bytes = _make_pdf_bytes(["Jane Doe", "Python FastAPI PostgreSQL engineer"])
        from backend.app.services.pdf_ingestion import ingest_resume_pdf

        uploaded = ingest_resume_pdf("jane.pdf", pdf_bytes, settings, db=db)
        job = analyze_and_store_job(
            JobAnalyzeRequest(
                title="Python Engineer",
                description="Seeking Python and FastAPI developer.",
            ),
            settings,
            db,
        )

        class _BrokenInferenceMatcher(SemanticMatcher):
            def _get_model(self):  # type: ignore[override]
                class _M:
                    def encode(self, texts):
                        raise RuntimeError("Simulated ONNX runtime failure")

                return _M()

        broken = _BrokenInferenceMatcher()
        res = analyze_resume_job_match(
            MatchAnalyzeRequest(document_id=uploaded.document_id, job_id=job.job_id),
            settings=settings,
            db=db,
            semantic_matcher=broken,
        )
        assert res.scoring_method == "lexical_only"
        assert res.semantic_available is False
        assert res.semantic_score is None
        assert res.fallback_warning is not None
    finally:
        db.close()


def test_skill_extraction_handles_negation_optional_and_learning() -> None:
    """Negated and non-required skills must be excluded; preferred/learning tagged."""
    extractor = SkillExtractor()

    resume_text = (
        "Experienced with Python and FastAPI. "
        "No experience with Kubernetes. "
        "Currently learning Docker."
    )
    resume_skills = extractor.extract_from_text(resume_text, context_mode="resume")
    names = {s.name: s for s in resume_skills}
    assert "Python" in names
    assert "FastAPI" in names
    assert "Kubernetes" not in names
    assert names["Docker"].mention_context == SkillContext.LEARNING.value

    all_mentions = {
        s.name: s for s in extractor.analyze_mentions(resume_text, context_mode="resume")
    }
    assert all_mentions["Kubernetes"].mention_context == SkillContext.NEGATED.value
    assert len(all_mentions["Kubernetes"].evidence_snippets) >= 1

    jd_text = (
        "Python is required for backend APIs. "
        "Redis experience is preferred. "
        "Docker is not required for this role."
    )
    jd_skills = extractor.extract_from_text(jd_text, context_mode="job")
    jd_map = {s.name: s for s in jd_skills}
    assert "Python" in jd_map
    assert "Redis" in jd_map
    assert "Docker" not in jd_map
    assert jd_map["Redis"].mention_context == SkillContext.PREFERRED.value

    gap_report = analyze_skill_gaps(
        resume_skills=[names["Python"]],
        job_skills=jd_skills,
        job_description=jd_text,
        job_title="Backend Engineer",
    )
    redis_detail = next(d for d in gap_report.priority_details if d.skill == "Redis")
    assert redis_detail.priority == SkillPriority.LOW


def test_bullet_rewriting_preserves_responsibility_and_metrics() -> None:
    """Bullet rewriter must not exaggerate participation/assistance into sole ownership."""
    worked = _rewrite_weak_bullet("Worked on backend APIs using Python")
    assert worked is not None
    assert "Engineered and delivered" not in worked.suggested_bullet
    assert worked.suggested_bullet.startswith("Contributed to ")
    assert worked.uses_placeholder is True

    helped = _rewrite_weak_bullet("Helped with PostgreSQL database queries")
    assert helped is not None
    assert "Engineered" not in helped.suggested_bullet
    assert helped.suggested_bullet.startswith("Supported ")

    quantified = _rewrite_weak_bullet("Built REST APIs reducing latency by 35%")
    assert quantified is None

    too_vague = _rewrite_weak_bullet("Worked on stuff")
    assert too_vague is None


def test_improvement_relevance_method_labels_accurately(tmp_path: Path) -> None:
    """Chunked relevance must use hybrid (TF-IDF + semantic) when model is ready."""
    settings, _ = _setup_isolated_env(tmp_path)
    matcher = get_semantic_matcher(
        model_name=settings.embedding_model_name,
        local_model_path=str(settings.embedding_local_path),
        model_cache_dir=str(settings.model_cache_dir),
        device=settings.embedding_device,
    )
    score, method, _ = _compute_chunked_relevance(
        resume_text="Built FastAPI services with PostgreSQL and Docker.",
        job_description="Seeking FastAPI backend developer with PostgreSQL.",
        semantic_matcher=matcher,
    )
    assert method == "hybrid"
    assert 0.0 <= score <= 100.0

    report = analyze_and_improve_resume(
        resume_text="Jane Doe\njane@example.com\nExperience\n- Worked on FastAPI APIs",
        resume_skills=[],
        settings=settings,
        job_description="FastAPI developer",
        semantic_matcher=None,
    )
    assert report.scoring_method == "lexical_only"
    assert "heuristic" in report.scoring_methodology.lower()


def test_failed_file_delete_preserves_db_and_orphans_endpoint(tmp_path: Path) -> None:
    """Failed filesystem delete must not remove DB row; orphans endpoint reports disk mismatches."""
    settings, db = _setup_isolated_env(tmp_path)

    def _override_db():
        yield db

    app.dependency_overrides[get_settings] = lambda: settings
    app.dependency_overrides[get_db] = _override_db
    client = TestClient(app)

    try:
        pdf_bytes = _make_pdf_bytes(["Alex Mercer", "Python FastAPI engineer"])
        resp = client.post(
            "/api/v1/resumes/upload",
            files={"file": ("alex.pdf", pdf_bytes, "application/pdf")},
        )
        assert resp.status_code == 200
        doc_id = resp.json()["document_id"]

        # Create an unrelated orphaned PDF in upload_dir
        orphan_path = settings.upload_dir / "orphan_leftover.pdf"
        orphan_path.write_bytes(b"%PDF-1.4\n%%EOF\n")

        orphans_resp = client.get("/api/v1/resumes/diagnostics/orphans")
        assert orphans_resp.status_code == 200
        assert "orphan_leftover.pdf" in orphans_resp.json()["orphaned_pdf_files"]

        # Simulate OS permission error during file deletion staging
        with patch(
            "backend.app.services.history_service.stage_resume_file_deletion",
            side_effect=OSError("Permission denied"),
        ):
            del_resp = client.delete(f"/api/v1/resumes/{doc_id}")
            assert del_resp.status_code == 500

        # DB record must still exist
        get_resp = client.get(f"/api/v1/resumes/{doc_id}")
        assert get_resp.status_code == 200

        # Clean delete succeeds and removes file + DB row
        del_ok = client.delete(f"/api/v1/resumes/{doc_id}")
        assert del_ok.status_code == 200
        assert not (settings.upload_dir / f"{doc_id}.pdf").exists()
    finally:
        app.dependency_overrides.clear()
        db.close()


def test_max_extracted_text_chars_enforced() -> None:
    """PDFs exceeding max_extracted_text_chars must be rejected with HTTP 413."""
    long_line = "Python FastAPI Docker " * 30
    pdf_bytes = _make_pdf_bytes([long_line for _ in range(15)])
    try:
        extract_text_from_pdf_bytes(
            content=pdf_bytes,
            max_page_count=20,
            document_id="test_limit",
            max_extracted_text_chars=200,
        )
        raise AssertionError("Expected ResumeValidationError for oversized extracted text")
    except Exception as exc:
        assert getattr(exc, "status_code", None) == 413


def test_chunk_limit_flag_and_negative_cosine_clamping() -> None:
    """Exceeding 24 chunks must flag truncation; negative cosine similarity must clamp to 0."""
    import numpy as np

    settings = get_settings()
    matcher = get_semantic_matcher(
        model_name=settings.embedding_model_name,
        local_model_path=str(settings.embedding_local_path),
        model_cache_dir=str(settings.model_cache_dir),
        device=settings.embedding_device,
    )
    huge_text = " ".join(["Distributed Python backend systems with FastAPI."] * 1500)
    score = matcher.compute_similarity(huge_text, "Python FastAPI engineer")
    assert matcher.last_chunk_truncated is True
    assert 0.0 <= score <= 100.0

    class _OpposingMatcher(SemanticMatcher):
        def _get_model(self):  # type: ignore[override]
            class _M:
                def encode(self, texts):
                    out = []
                    for idx, _ in enumerate(texts):
                        v = np.zeros(4, dtype=float)
                        v[0] = 1.0 if idx == 0 else -1.0
                        out.append(v)
                    return np.vstack(out)

            return _M()

    neg_score = _OpposingMatcher().compute_similarity("resume text", "job text")
    assert neg_score == 0.0

