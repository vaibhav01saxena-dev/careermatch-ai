from __future__ import annotations

from datetime import datetime, timedelta, timezone
from pathlib import Path

import pymupdf
import pytest
from fastapi.testclient import TestClient

from backend.app.core.config import Settings, get_settings
from backend.app.core.demo import (
    DEMO_SEED_SESSION_ID,
    cleanup_expired_demo_records,
    demo_rate_limiter,
    inference_rate_limiter,
    seed_demo_resumes,
    session_create_rate_limiter,
    upload_rate_limiter,
)
from backend.app.db.models import (
    DemoSession,
    JobDescription,
    MatchingAnalysis,
    Resume,
    ResumeImprovementReport,
)
from backend.app.db.session import get_db, get_engine, get_session_factory, init_db
from backend.app.main import app


def _make_pdf_bytes(text: str = "Python FastAPI Docker PostgreSQL Engineer\n- Built REST APIs handling 300+ requests/day.") -> bytes:
    doc = pymupdf.open()
    page = doc.new_page()
    page.insert_text((72, 72), text)
    pdf_bytes = doc.tobytes()
    doc.close()
    return pdf_bytes


def _reset_limiters() -> None:
    demo_rate_limiter._hits.clear()
    session_create_rate_limiter._hits.clear()
    upload_rate_limiter._hits.clear()
    inference_rate_limiter._hits.clear()


@pytest.fixture()
def public_client(tmp_path: Path):
    db_path = tmp_path / "public_test.db"
    db_url = f"sqlite:///{db_path.as_posix()}"

    test_settings = Settings(
        demo_mode=True,
        demo_session_ttl_minutes=60,
        demo_session_secret="test-secret-for-public-mode-unit-tests",
        demo_rate_limit_per_minute=50,
        demo_max_analyses_total=50,
        public_max_resumes_per_session=5,
        public_max_analyses_per_session=20,
        public_session_create_rate_limit_per_minute=20,
        public_upload_rate_limit_per_minute=20,
        public_global_upload_rate_limit_per_minute=30,
        public_inference_rate_limit_per_minute=20,
        public_global_inference_rate_limit_per_minute=30,
        database_url=db_url,
        upload_dir=tmp_path / "uploads",
        jobs_dir=tmp_path / "jobs",
        analyses_dir=tmp_path / "analyses",
    )

    engine = get_engine(db_url)
    session_factory = get_session_factory(db_url)
    init_db(db_url)

    with session_factory() as db:
        seed_demo_resumes(db)

    def override_get_db():
        db = session_factory()
        try:
            yield db
        finally:
            db.close()

    _reset_limiters()
    app.dependency_overrides[get_settings] = lambda: test_settings
    app.dependency_overrides[get_db] = override_get_db

    try:
        with TestClient(app) as client:
            yield client, session_factory, test_settings
    finally:
        app.dependency_overrides.clear()
        _reset_limiters()
        engine.dispose()


def _create_session(client: TestClient) -> dict[str, str]:
    resp = client.post("/api/v1/sessions")
    assert resp.status_code == 201
    token = resp.headers.get("X-Demo-Session")
    assert token and "." in token
    return {"X-Demo-Session": token}


def test_public_health_and_seeded_resumes(public_client):
    client, _, _ = public_client
    health = client.get("/health")
    assert health.status_code == 200
    assert health.json()["demo_mode"] is True

    headers = _create_session(client)
    resumes_resp = client.get("/api/v1/resumes", headers=headers)
    assert resumes_resp.status_code == 200
    items = resumes_resp.json()["items"]
    ids = {item["document_id"] for item in items}
    assert {"demo_backend_jordan", "demo_ml_priya", "demo_fullstack_sam"}.issubset(ids)
    assert all(item["is_sample"] is True for item in items)


def test_public_personal_upload_and_full_workflow(public_client):
    client, _, settings = public_client
    headers = _create_session(client)
    pdf_bytes = _make_pdf_bytes()

    upload_resp = client.post(
        "/api/v1/resumes/upload",
        headers=headers,
        files={"file": ("my_resume.pdf", pdf_bytes, "application/pdf")},
    )
    assert upload_resp.status_code == 200
    doc_id = upload_resp.json()["document_id"]
    assert (settings.upload_dir / f"{doc_id}.pdf").exists()

    skills_resp = client.post(f"/api/v1/resumes/{doc_id}/extract-skills", headers=headers)
    assert skills_resp.status_code == 200
    assert skills_resp.json()["total_skills"] > 0

    job_resp = client.post(
        "/api/v1/jobs/analyze",
        headers=headers,
        json={
            "title": "Backend Engineer",
            "company": "Example Corp",
            "description": "Python FastAPI PostgreSQL Docker REST API engineer.",
        },
    )
    assert job_resp.status_code == 200
    job_id = job_resp.json()["job_id"]

    match_resp = client.post(
        "/api/v1/matching/analyze",
        headers=headers,
        json={"document_id": doc_id, "job_id": job_id},
    )
    assert match_resp.status_code == 200
    analysis_id = match_resp.json()["analysis_id"]
    assert match_resp.json()["combined_score"] > 0

    imp_resp = client.post(f"/api/v1/improvements/analysis/{analysis_id}", headers=headers)
    assert imp_resp.status_code == 200
    assert imp_resp.json()["overall_quality_score"] >= 0


def test_unauthorized_and_forged_sessions_rejected(public_client):
    client, _, _ = public_client
    pdf_bytes = _make_pdf_bytes()

    # Missing session credential -> 401
    assert client.post(
        "/api/v1/resumes/upload",
        files={"file": ("r.pdf", pdf_bytes, "application/pdf")},
    ).status_code == 401
    assert client.post(
        "/api/v1/jobs/analyze",
        json={"title": "Eng", "company": "Co", "description": "Python FastAPI SQL"},
    ).status_code == 401
    assert client.get("/api/v1/matching/history").status_code == 401
    assert client.get("/api/v1/sessions/current").status_code == 401
    assert client.delete("/api/v1/sessions/current").status_code == 401

    # Client-invented or forged session credential -> 401
    forged = {"X-Demo-Session": "pub_forged_client_id.deadbeefdeadbeefdeadbeefdeadbeef"}
    assert client.get("/api/v1/resumes", headers=forged).status_code == 401
    assert client.post(
        "/api/v1/resumes/upload",
        headers=forged,
        files={"file": ("r.pdf", pdf_bytes, "application/pdf")},
    ).status_code == 401
    assert client.get("/api/v1/matching/history", headers=forged).status_code == 401


def test_cross_session_isolation_and_sample_protection(public_client):
    client, _, settings = public_client
    headers_a = _create_session(client)
    headers_b = _create_session(client)

    # Visitor A uploads a personal resume and runs matching + improvement
    upload_resp = client.post(
        "/api/v1/resumes/upload",
        headers=headers_a,
        files={"file": ("visitor_a.pdf", _make_pdf_bytes(), "application/pdf")},
    )
    assert upload_resp.status_code == 200
    doc_a = upload_resp.json()["document_id"]

    job_resp = client.post(
        "/api/v1/jobs/analyze",
        headers=headers_a,
        json={"title": "Backend Engineer", "company": "Acme", "description": "Python FastAPI PostgreSQL"},
    )
    assert job_resp.status_code == 200
    job_a = job_resp.json()["job_id"]

    match_resp = client.post(
        "/api/v1/matching/analyze",
        headers=headers_a,
        json={"document_id": doc_a, "job_id": job_a},
    )
    assert match_resp.status_code == 200
    analysis_a = match_resp.json()["analysis_id"]
    assert client.post(f"/api/v1/improvements/analysis/{analysis_a}", headers=headers_a).status_code == 200

    # Visitor B cannot view, extract, match, or delete Visitor A's personal data
    assert client.get(f"/api/v1/resumes/{doc_a}", headers=headers_b).status_code == 404
    assert client.post(f"/api/v1/resumes/{doc_a}/extract-skills", headers=headers_b).status_code == 404
    assert client.delete(f"/api/v1/resumes/{doc_a}", headers=headers_b).status_code == 404
    assert client.get(f"/api/v1/matching/{analysis_a}", headers=headers_b).status_code == 404
    assert client.get(f"/api/v1/matching/{analysis_a}/skill-gaps", headers=headers_b).status_code == 404
    assert client.post(f"/api/v1/improvements/analysis/{analysis_a}", headers=headers_b).status_code == 404
    assert client.get(f"/api/v1/improvements/analysis/{analysis_a}", headers=headers_b).status_code == 404
    assert client.get("/api/v1/matching/history", headers=headers_b).json()["total"] == 0

    # Shared sample resumes cannot be deleted (403); orphan diagnostics blocked (403)
    assert client.delete("/api/v1/resumes/demo_backend_jordan", headers=headers_a).status_code == 403
    assert client.get("/api/v1/resumes/diagnostics/orphans", headers=headers_a).status_code == 403

    # Visitor A can manually delete all their own session data immediately
    del_resp = client.delete("/api/v1/sessions/current", headers=headers_a)
    assert del_resp.status_code == 200
    assert del_resp.json()["deleted_resumes"] == 1
    assert not (settings.upload_dir / f"{doc_a}.pdf").exists()
    # Shared sample resumes remain intact
    assert len(client.get("/api/v1/resumes", headers=headers_b).json()["items"]) == 3


def test_public_oversized_and_corrupted_pdf_rejected(public_client):
    client, _, _ = public_client
    headers = _create_session(client)

    oversized = b"%PDF-1.4\n" + (b"0" * (5 * 1024 * 1024 + 100))
    resp_big = client.post(
        "/api/v1/resumes/upload",
        headers=headers,
        files={"file": ("big.pdf", oversized, "application/pdf")},
    )
    assert resp_big.status_code == 413

    corrupted = b"%PDF-1.4\nnot-actually-valid-pdf-objects"
    resp_bad = client.post(
        "/api/v1/resumes/upload",
        headers=headers,
        files={"file": ("bad.pdf", corrupted, "application/pdf")},
    )
    assert resp_bad.status_code == 400


def test_public_resource_limits_and_rate_limiting(tmp_path: Path):
    db_path = tmp_path / "limits_test.db"
    db_url = f"sqlite:///{db_path.as_posix()}"
    limited_settings = Settings(
        demo_mode=True,
        demo_session_secret="limit-test-secret",
        public_max_resumes_per_session=1,
        public_session_create_rate_limit_per_minute=2,
        public_upload_rate_limit_per_minute=5,
        database_url=db_url,
        upload_dir=tmp_path / "uploads",
    )
    engine = get_engine(db_url)
    session_factory = get_session_factory(db_url)
    init_db(db_url)

    def override_get_db():
        db = session_factory()
        try:
            yield db
        finally:
            db.close()

    _reset_limiters()
    app.dependency_overrides[get_settings] = lambda: limited_settings
    app.dependency_overrides[get_db] = override_get_db
    try:
        with TestClient(app) as client:
            h1 = _create_session(client)
            pdf = _make_pdf_bytes()
            assert client.post(
                "/api/v1/resumes/upload",
                headers=h1,
                files={"file": ("one.pdf", pdf, "application/pdf")},
            ).status_code == 200
            # Exceeding per-session resume cap -> 429
            assert client.post(
                "/api/v1/resumes/upload",
                headers=h1,
                files={"file": ("two.pdf", pdf, "application/pdf")},
            ).status_code == 429

            # Session creation rate limit (2/min per IP) -> 3rd returns 429
            _create_session(client)
            assert client.post("/api/v1/sessions").status_code == 429
    finally:
        app.dependency_overrides.clear()
        _reset_limiters()
        engine.dispose()


def test_session_expiration_cleanup_and_unlink_recovery(public_client, monkeypatch):
    client, session_factory, settings = public_client
    headers = _create_session(client)
    upload_resp = client.post(
        "/api/v1/resumes/upload",
        headers=headers,
        files={"file": ("expiring.pdf", _make_pdf_bytes(), "application/pdf")},
    )
    assert upload_resp.status_code == 200
    doc_id = upload_resp.json()["document_id"]
    pdf_path = settings.upload_dir / f"{doc_id}.pdf"
    assert pdf_path.exists()

    # Force session expiration in DB
    token_session_id = headers["X-Demo-Session"].split(".")[0]
    with session_factory() as db:
        sess = db.get(DemoSession, token_session_id)
        assert sess is not None
        sess.expires_at = datetime.now(timezone.utc) - timedelta(minutes=5)
        db.commit()

    # Using expired token returns 401
    assert client.get("/api/v1/sessions/current", headers=headers).status_code == 401

    # Verify failed filesystem unlink recovery during cleanup
    h2 = _create_session(client)
    up2 = client.post(
        "/api/v1/resumes/upload",
        headers=h2,
        files={"file": ("expiring2.pdf", _make_pdf_bytes(), "application/pdf")},
    )
    doc2 = up2.json()["document_id"]
    sess2_id = h2["X-Demo-Session"].split(".")[0]
    with session_factory() as db:
        s2 = db.get(DemoSession, sess2_id)
        assert s2 is not None
        s2.expires_at = datetime.now(timezone.utc) - timedelta(minutes=5)
        db.commit()

    orig_unlink = Path.unlink

    def flaky_unlink(self: Path, *args, **kwargs):
        if doc2 in self.name:
            raise OSError("Simulated Windows file lock")
        return orig_unlink(self, *args, **kwargs)

    monkeypatch.setattr(Path, "unlink", flaky_unlink)
    with session_factory() as db:
        cleanup_expired_demo_records(db, settings)
        assert db.get(Resume, doc2) is None
        assert db.get(DemoSession, sess2_id) is None
        assert db.query(Resume).filter(Resume.session_id == DEMO_SEED_SESSION_ID).count() == 3
