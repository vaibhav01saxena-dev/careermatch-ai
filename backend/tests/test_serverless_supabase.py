from __future__ import annotations

from pathlib import Path

import pymupdf
import pytest
from fastapi.testclient import TestClient

from datetime import datetime, timedelta, timezone

from backend.app.core.config import (
    Settings,
    _resolve_database_url,
    _resolve_demo_session_secret,
    get_settings,
)
from backend.app.core.demo import (
    DemoRateLimiter,
    cleanup_expired_demo_records,
    seed_demo_resumes,
)
from backend.app.db.models import PendingStorageDeletion, PendingUpload
from backend.app.db.session import get_db, get_engine, get_session_factory, init_db
from backend.app.main import app


def _make_pdf_bytes() -> bytes:
    doc = pymupdf.open()
    page = doc.new_page()
    page.insert_text((72, 72), "Serverless Candidate\nSkills: Python, FastAPI, PostgreSQL")
    data = doc.tobytes()
    doc.close()
    return data


def test_postgres_url_normalization(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("CAREERMATCH_DATABASE_URL", raising=False)
    monkeypatch.delenv("POSTGRES_URL", raising=False)
    monkeypatch.setenv("DATABASE_URL", "postgres://user:pass@db.example.com:6543/postgres")
    assert (
        _resolve_database_url()
        == "postgresql+psycopg2://user:pass@db.example.com:6543/postgres"
    )

    monkeypatch.setenv("DATABASE_URL", "postgresql://user:pass@db.example.com:6543/postgres")
    assert (
        _resolve_database_url()
        == "postgresql+psycopg2://user:pass@db.example.com:6543/postgres"
    )


def test_db_backed_rate_limiter_shared_across_instances(tmp_path: Path) -> None:
    db_url = f"sqlite:///{(tmp_path / 'rl.db').as_posix()}"
    init_db(db_url)
    sf = get_session_factory(db_url)
    limiter_a = DemoRateLimiter()
    limiter_b = DemoRateLimiter()

    with sf() as db:
        limiter_a.check("sess:shared", 2, db=db)
        limiter_b.check("sess:shared", 2, db=db)
        from fastapi import HTTPException

        with pytest.raises(HTTPException) as exc:
            limiter_a.check("sess:shared", 2, db=db)
        assert exc.value.status_code == 429


def test_serverless_info_cron_and_signed_storage_ingest(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    db_url = f"sqlite:///{(tmp_path / 'supa.db').as_posix()}"
    test_settings = Settings(
        demo_mode=True,
        is_serverless=True,
        demo_session_secret="serverless-test-secret",
        supabase_url="https://example.supabase.co",
        supabase_service_role_key="service-role-test-key",
        supabase_storage_bucket="careermatch-resumes",
        cron_secret="cron-secret-123",
        database_url=db_url,
        upload_dir=tmp_path / "uploads",
    )
    engine = get_engine(db_url)
    sf = get_session_factory(db_url)
    init_db(db_url)
    with sf() as db:
        seed_demo_resumes(db)

    def override_get_db():
        db = sf()
        try:
            yield db
        finally:
            db.close()

    pdf_bytes = _make_pdf_bytes()
    stored_objects: dict[str, bytes] = {}

    monkeypatch.setattr(
        "backend.app.api.resumes.create_signed_upload_url",
        lambda sid, doc_id, _s: {
            "signed_url": f"https://example.supabase.co/upload/{sid}/{doc_id}",
            "token": "tok",
            "path": f"{sid}/{doc_id}.pdf",
        },
    )
    monkeypatch.setattr(
        "backend.app.api.resumes.download_private_object",
        lambda sid, doc_id, _s, max_bytes: pdf_bytes,
    )
    monkeypatch.setattr(
        "backend.app.services.pdf_ingestion.upload_private_object",
        lambda sid, doc_id, content, _s: stored_objects.__setitem__(
            f"{sid}/{doc_id}.pdf", content
        )
        or f"{sid}/{doc_id}.pdf",
    )
    monkeypatch.setattr(
        "backend.app.services.history_service.delete_private_object",
        lambda sid, doc_id, _s: stored_objects.pop(f"{sid}/{doc_id}.pdf", None) is not None,
    )

    app.dependency_overrides[get_settings] = lambda: test_settings
    app.dependency_overrides[get_db] = override_get_db
    try:
        with TestClient(app) as client:
            info = client.get("/api/v1/info")
            assert info.status_code == 200
            assert info.json()["demo_mode"] is True

            # Cron cleanup requires CRON_SECRET
            assert client.get("/api/v1/sessions/cleanup").status_code == 401
            assert (
                client.get(
                    "/api/v1/sessions/cleanup",
                    headers={"Authorization": "Bearer cron-secret-123"},
                ).status_code
                == 200
            )

            # Signed upload URL + ingest from private storage
            sess = client.post("/api/v1/sessions")
            assert sess.status_code == 201
            headers = {"X-Demo-Session": sess.headers["X-Demo-Session"]}

            signed = client.post(
                "/api/v1/resumes/upload-url",
                headers=headers,
                json={"filename": "large_resume.pdf", "file_size_bytes": 4_500_000},
            )
            assert signed.status_code == 200
            assert signed.json()["storage_enabled"] is True
            doc_id = signed.json()["document_id"]
            # Simulate direct browser PUT to private Supabase Storage signed URL
            sess_id = headers["X-Demo-Session"].split(".")[0]
            stored_objects[f"{sess_id}/{doc_id}.pdf"] = pdf_bytes

            ingested = client.post(
                "/api/v1/resumes/ingest-storage",
                headers=headers,
                json={"document_id": doc_id, "filename": "large_resume.pdf"},
            )
            assert ingested.status_code == 200
            assert ingested.json()["document_id"] == doc_id
            assert len(stored_objects) == 1

            # Deleting resume also deletes private storage object
            assert client.delete(f"/api/v1/resumes/{doc_id}", headers=headers).status_code == 200
            assert len(stored_objects) == 0

            # Retryable cleanup queue for failed deletions & abandoned signed uploads
            fail_delete = {"fail": True}
            monkeypatch.setattr(
                "backend.app.core.demo.delete_private_object",
                lambda sid, d_id, _s: False if fail_delete["fail"] else True,
            )
            with sf() as db:
                now = datetime.now(timezone.utc)
                db.add(
                    PendingUpload(
                        document_id="abandoned_doc_1234",
                        session_id="pub_expired_session_1234",
                        created_at=now - timedelta(minutes=30),
                        expires_at=now - timedelta(minutes=5),
                    )
                )
                db.commit()
                stats1 = cleanup_expired_demo_records(db, test_settings)
                assert stats1["purged_abandoned_uploads"] == 1
                assert stats1["pending_deletions"] >= 1
                assert db.query(PendingStorageDeletion).count() == 1

                # Retry succeeds once storage recovers
                fail_delete["fail"] = False
                stats2 = cleanup_expired_demo_records(db, test_settings)
                assert stats2["retried_deletions"] == 1
                assert db.query(PendingStorageDeletion).count() == 0
    finally:
        app.dependency_overrides.clear()
        engine.dispose()


def test_serverless_missing_config_fails_safely(monkeypatch: pytest.MonkeyPatch) -> None:
    import backend.app.core.config as cfg

    monkeypatch.setattr(cfg, "IS_VERCEL_SERVERLESS", True)
    monkeypatch.delenv("CAREERMATCH_DATABASE_URL", raising=False)
    monkeypatch.delenv("POSTGRES_URL", raising=False)
    monkeypatch.delenv("DATABASE_URL", raising=False)
    monkeypatch.delenv("CAREERMATCH_ALLOW_EPHEMERAL_SQLITE", raising=False)
    monkeypatch.delenv("CAREERMATCH_DEMO_SESSION_SECRET", raising=False)

    with pytest.raises(RuntimeError, match="Supabase PostgreSQL configuration"):
        _resolve_database_url()
    with pytest.raises(RuntimeError, match="CAREERMATCH_DEMO_SESSION_SECRET"):
        _resolve_demo_session_secret()
