"""Targeted regression tests for the portfolio-quality accuracy sprint."""

from pathlib import Path

import numpy as np
from fastapi.testclient import TestClient

from backend.app.api.matching import get_configured_semantic_matcher
from backend.app.core.config import Settings, get_settings
from backend.app.core.demo import (
    DEMO_SEED_SESSION_ID,
    DEMO_SYNTHETIC_RESUMES,
    seed_demo_resumes,
)
from backend.app.db.models import Resume
from backend.app.db.session import get_db, get_engine, get_session_factory, init_db
from backend.app.main import app
from backend.app.ml.resume_improver import (
    _extract_quantifiable_metrics,
    _rewrite_weak_bullet,
    analyze_and_improve_resume,
)
from backend.app.ml.semantic_matcher import SemanticMatcher
from backend.app.ml.skill_extractor import SkillContext, SkillExtractor
from backend.app.ml.skill_gap_analyzer import SkillPriority, analyze_skill_gaps


class _StubEmbeddingModel:
    def encode(self, texts: list[str]) -> np.ndarray:
        return np.array([[0.8, 0.3] for _ in texts], dtype=float)


def _get_demo_jordan_text() -> str:
    return next(
        item["extracted_text"]
        for item in DEMO_SYNTHETIC_RESUMES
        if item["id"] == "demo_backend_jordan"
    )


def test_taxonomy_detects_sqlalchemy_rest_apis_and_common_skills() -> None:
    """Detect SQLAlchemy, REST API/APIs, and expanded skills without false positives."""
    extractor = SkillExtractor()

    jordan_skills = {
        s.name for s in extractor.extract_from_text(_get_demo_jordan_text(), context_mode="resume")
    }
    for expected in {
        "Python",
        "FastAPI",
        "PostgreSQL",
        "SQLAlchemy",
        "REST API",
        "Microservices",
        "Docker",
        "GitHub Actions",
        "CI/CD",
        "Git",
        "Linux",
    }:
        assert expected in jordan_skills, f"Expected {expected} in {jordan_skills}"

    rest_text = "Designed REST APIs, a REST API gateway, and RESTful APIs. Handled the rest of the team."
    rest_skills = {s.name: s for s in extractor.extract_from_text(rest_text)}
    assert "REST API" in rest_skills
    assert rest_skills["REST API"].occurrences == 3

    negative_prose = "Took a short rest, showed great interest, and worked near a forest."
    assert extractor.extract_from_text(negative_prose) == []

    expanded_text = (
        "Built C# and ASP.NET Core services alongside GraphQL, Next.js, Tailwind CSS, "
        "pytest, Pandas, NumPy, Transformers, ONNX Runtime, Prisma, and Nginx."
    )
    expanded_names = {s.name for s in extractor.extract_from_text(expanded_text)}
    for expected in {
        "C#",
        ".NET",
        "GraphQL",
        "Next.js",
        "Tailwind CSS",
        "pytest",
        "Pandas",
        "NumPy",
        "Transformers",
        "ONNX Runtime",
        "Prisma",
        "Nginx",
    }:
        assert expected in expanded_names, f"Missing {expected}"
    assert "C++" not in expanded_names
    assert "Java" not in expanded_names

    # SQLAlchemy must not produce a duplicate bare SQL hit
    sa_only = extractor.extract_from_text("Used SQLAlchemy ORM models.")
    assert {s.name for s in sa_only} == {"SQLAlchemy"}

    # Preserve negation and learning-only contexts
    ctx_text = "No experience with Kubernetes. Currently learning Python."
    ctx_skills = {s.name: s for s in extractor.extract_from_text(ctx_text, context_mode="resume")}
    assert "Kubernetes" not in ctx_skills
    assert ctx_skills["Python"].mention_context == SkillContext.LEARNING.value


def test_seed_demo_resumes_refreshes_stale_extracted_skills(tmp_path: Path) -> None:
    """Existing demo_seed rows must refresh stale extracted_skills after taxonomy updates."""
    db_url = f"sqlite:///{(tmp_path / 'demo_refresh.db').as_posix()}"
    engine = get_engine(db_url)
    session_factory = get_session_factory(db_url)
    init_db(db_url)
    try:
        with session_factory() as db:
            # Simulate an older seeded row missing SQLAlchemy and REST API
            db.add(
                Resume(
                    id="demo_backend_jordan",
                    original_filename="jordan_taylor_backend_demo.pdf",
                    stored_filename="demo_backend_jordan.pdf",
                    extracted_text=_get_demo_jordan_text(),
                    pages_json=[{"page_number": 1, "text": _get_demo_jordan_text(), "has_text": True}],
                    page_count=1,
                    extracted_skills=[
                        {
                            "name": "Python",
                            "category": "Technical Skills",
                            "matched_text": ["Python"],
                            "occurrences": 1,
                            "pages": [1],
                            "mention_context": "positive",
                            "evidence_snippets": [],
                        }
                    ],
                    processing_status="ready",
                    session_id=DEMO_SEED_SESSION_ID,
                )
            )
            db.commit()

            seed_demo_resumes(db)

            refreshed = db.get(Resume, "demo_backend_jordan")
            assert refreshed is not None
            names = {s["name"] for s in refreshed.extracted_skills}
            assert {"SQLAlchemy", "REST API", "Microservices", "GitHub Actions"}.issubset(names)
            assert db.query(Resume).filter(Resume.session_id == DEMO_SEED_SESSION_ID).count() == 3
    finally:
        engine.dispose()


def test_quantifiable_achievement_detection_and_exclusions() -> None:
    """Detect diverse real metrics while excluding dates, phone numbers, and versions."""
    jordan_text = _get_demo_jordan_text()
    jordan_metrics = _extract_quantifiable_metrics(jordan_text)
    assert any("450+ daily requests" in m.lower() for m in jordan_metrics), jordan_metrics

    rich_text = (
        "Cut latency by 20-30% (450ms to 120ms), saved $50k-$75k annually, "
        "achieved 3x throughput serving 10k+ monthly active users and 1,200 rps across 2M rows and 1.5GB datasets."
    )
    rich_metrics = _extract_quantifiable_metrics(rich_text)
    assert len(rich_metrics) >= 7, rich_metrics

    noise_text = (
        "Contact +1 555-123-4567 or (555) 987-6543. "
        "Experience: Jan 2021 - Dec 2024, updated 01/15/2025, 2024-06-01. "
        "Stack: Python 3.13, React 18, Node 20, PostgreSQL 16, v2.4.1, HTTP/2, ES6."
    )
    assert _extract_quantifiable_metrics(noise_text) == []


def test_bullet_rewriter_never_adds_placeholder_to_quantified_bullets() -> None:
    """Quantified bullets must preserve metrics and never receive metric placeholders."""
    jordan_quant = "Built PostgreSQL schemas and SQLAlchemy ORM models handling 450+ daily requests."
    assert _rewrite_weak_bullet(jordan_quant) is None

    weak_quant = "Worked on FastAPI microservices handling 450+ daily requests."
    rewritten = _rewrite_weak_bullet(weak_quant)
    assert rewritten is not None
    assert rewritten.uses_placeholder is False
    assert "450+ daily requests" in rewritten.suggested_bullet
    assert "[add measurable outcome" not in rewritten.suggested_bullet
    assert rewritten.suggested_bullet.startswith("Contributed to ")

    weak_unquant = "Helped with Docker containerization and GitHub Actions CI/CD test suites."
    rewritten_unquant = _rewrite_weak_bullet(weak_unquant)
    assert rewritten_unquant is not None
    assert rewritten_unquant.uses_placeholder is True
    assert "[add measurable outcome" in rewritten_unquant.suggested_bullet
    assert rewritten_unquant.suggested_bullet.startswith("Supported ")


def test_required_preferred_not_required_and_ambiguous_consistency() -> None:
    """'preferred but not required' stays in comparison as preferred/Low Priority end-to-end."""
    extractor = SkillExtractor()
    jd_text = (
        "Python, FastAPI, PostgreSQL, SQLAlchemy, and REST APIs are required. "
        "Redis and Kubernetes are preferred but not required. "
        "Docker is not required for this role."
    )
    job_skills = extractor.extract_from_text(jd_text, context_mode="job")
    jd_map = {s.name: s for s in job_skills}

    assert jd_map["Python"].mention_context == SkillContext.REQUIRED.value
    assert jd_map["SQLAlchemy"].mention_context == SkillContext.REQUIRED.value
    assert jd_map["REST API"].mention_context == SkillContext.REQUIRED.value
    assert jd_map["Redis"].mention_context == SkillContext.PREFERRED.value
    assert jd_map["Kubernetes"].mention_context == SkillContext.PREFERRED.value
    assert "Docker" not in jd_map

    # Mixed contrast clause
    mixed = {
        s.name: s
        for s in extractor.extract_from_text(
            "Python is required, but Redis is preferred.", context_mode="job"
        )
    }
    assert mixed["Python"].mention_context == SkillContext.REQUIRED.value
    assert mixed["Redis"].mention_context == SkillContext.PREFERRED.value

    # Repeated preferred mentions stay Low Priority
    repeated_pref_jd = "Redis is preferred. Nice to have Redis caching experience."
    repeated_pref_skills = extractor.extract_from_text(repeated_pref_jd, context_mode="job")
    rep_gap = analyze_skill_gaps([], repeated_pref_skills, repeated_pref_jd, "Backend Engineer")
    assert rep_gap.priority_classification[SkillPriority.LOW.value] == ["Redis"]
    assert rep_gap.priority_classification[SkillPriority.HIGH.value] == []

    # Ambiguous mention stays Medium Priority rather than High Priority mandatory
    amb_jd = "GraphQL is required for service A. GraphQL is not required for service B."
    amb_skills = extractor.extract_from_text(amb_jd, context_mode="job")
    assert {s.name: s.mention_context for s in amb_skills}["GraphQL"] == SkillContext.AMBIGUOUS.value
    amb_gap = analyze_skill_gaps([], amb_skills, amb_jd, "Backend Engineer")
    assert amb_gap.priority_classification[SkillPriority.MEDIUM.value] == ["GraphQL"]
    assert amb_gap.priority_classification[SkillPriority.HIGH.value] == []

    # End-to-end consistency using actual demo_backend_jordan resume
    jordan_text = _get_demo_jordan_text()
    jordan_skills = extractor.extract_from_text(jordan_text, context_mode="resume")
    gap_report = analyze_skill_gaps(jordan_skills, job_skills, jd_text, "Backend Python Engineer")

    assert set(gap_report.matching_skills) == {
        "Python",
        "FastAPI",
        "PostgreSQL",
        "SQLAlchemy",
        "REST API",
    }
    assert set(gap_report.missing_skills) == {"Redis", "Kubernetes"}
    assert set(gap_report.priority_classification[SkillPriority.LOW.value]) == {
        "Redis",
        "Kubernetes",
    }
    assert gap_report.priority_classification[SkillPriority.HIGH.value] == []
    assert any("optional/preferred" in r.lower() for r in gap_report.recommendations)

    improvement = analyze_and_improve_resume(
        resume_text=jordan_text,
        resume_skills=jordan_skills,
        settings=Settings(),
        job_description=jd_text,
        job_title="Backend Python Engineer",
        gap_report=gap_report,
        semantic_matcher=None,
        job_skills=job_skills,
    )

    ach_dim = next(d for d in improvement.score_breakdown if d.dimension == "Achievement Clarity")
    assert "1 quantifiable metric" in ach_dim.reason
    assert ach_dim.score == 22.5

    skills_dim = next(d for d in improvement.score_breakdown if d.dimension == "Skills Alignment")
    assert "5/5 required/core" in skills_dim.reason
    assert "0/2 preferred/optional" in skills_dim.reason
    assert skills_dim.score >= 90.0

    # Preferred-only missing skills must not trigger missing core skill or responsibility alerts
    for rec in improvement.recommendations:
        assert "missing high-priority job skills" not in rec.problem.lower()
        assert "preferred but not required" not in rec.evidence.lower()

    assert "do not guarantee ats" in improvement.scoring_methodology.lower()
    assert "predict hiring" in improvement.scoring_methodology.lower()

    # Zero false placeholders on quantified bullets in demo_backend_jordan
    for b in improvement.bullet_improvements:
        if "450+ daily requests" in b.original_bullet:
            assert b.uses_placeholder is False
            assert "[add measurable outcome" not in b.suggested_bullet


def test_public_api_demo_jordan_end_to_end_consistency(tmp_path: Path) -> None:
    """Verify full API flow with demo_backend_jordan produces consistent reports."""
    db_url = f"sqlite:///{(tmp_path / 'api_consistency.db').as_posix()}"
    settings = Settings(
        demo_mode=True,
        demo_session_secret="consistency-test-secret",
        database_url=db_url,
        upload_dir=tmp_path / "uploads",
    )
    engine = get_engine(db_url)
    session_factory = get_session_factory(db_url)
    init_db(db_url)
    with session_factory() as db:
        seed_demo_resumes(db)

    matcher = SemanticMatcher(model_name="stub")
    matcher._model = _StubEmbeddingModel()

    def override_db():
        with session_factory() as db:
            yield db

    app.dependency_overrides[get_settings] = lambda: settings
    app.dependency_overrides[get_db] = override_db
    app.dependency_overrides[get_configured_semantic_matcher] = lambda: matcher
    try:
        with TestClient(app) as client:
            sess = client.post("/api/v1/sessions")
            headers = {"X-Demo-Session": sess.headers["X-Demo-Session"]}

            job_resp = client.post(
                "/api/v1/jobs/analyze",
                headers=headers,
                json={
                    "title": "Backend Engineer",
                    "company": "VerifyCorp",
                    "description": (
                        "Python, FastAPI, PostgreSQL, SQLAlchemy, and REST APIs are required. "
                        "Redis and Kubernetes are preferred but not required."
                    ),
                },
            )
            assert job_resp.status_code == 200
            job_id = job_resp.json()["job_id"]

            match_resp = client.post(
                "/api/v1/matching/analyze",
                headers=headers,
                json={"document_id": "demo_backend_jordan", "job_id": job_id},
            )
            assert match_resp.status_code == 200
            match_data = match_resp.json()
            analysis_id = match_data["analysis_id"]

            assert set(match_data["matching_skills"]) == {
                "Python",
                "FastAPI",
                "PostgreSQL",
                "SQLAlchemy",
                "REST API",
            }
            assert set(match_data["missing_skills"]) == {"Redis", "Kubernetes"}

            gaps = client.get(
                f"/api/v1/matching/{analysis_id}/skill-gaps", headers=headers
            ).json()
            assert gaps["matching_skills"] == match_data["matching_skills"]
            assert gaps["missing_skills"] == match_data["missing_skills"]
            assert set(gaps["priority_classification"]["Low Priority"]) == {
                "Redis",
                "Kubernetes",
            }
            assert gaps["priority_classification"]["High Priority"] == []

            imp = client.post(
                f"/api/v1/improvements/analysis/{analysis_id}", headers=headers
            ).json()
            assert all(
                "missing high-priority job skills" not in r["problem"].lower()
                for r in imp["recommendations"]
            )
            assert all(
                "preferred but not required" not in r["evidence"].lower()
                for r in imp["recommendations"]
            )
            ach = next(d for d in imp["score_breakdown"] if d["dimension"] == "Achievement Clarity")
            assert "1 quantifiable metric" in ach["reason"]
    finally:
        app.dependency_overrides.clear()
        engine.dispose()
