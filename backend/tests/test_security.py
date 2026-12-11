"""Security hardening and regression tests for CareerMatch AI."""

from pathlib import Path

import pymupdf
from fastapi.testclient import TestClient

from backend.app.core.config import Settings, get_settings
from backend.app.main import app


def test_security_headers_and_cors_policy() -> None:
    """Verify security headers are present and untrusted origins are not allowed."""
    with TestClient(app) as client:
        resp = client.get("/health", headers={"Origin": "http://localhost:5173"})
        assert resp.status_code == 200
        assert resp.headers["x-content-type-options"] == "nosniff"
        assert resp.headers["x-frame-options"] == "DENY"
        assert resp.headers["referrer-policy"] == "strict-origin-when-cross-origin"
        assert "camera=()" in resp.headers["permissions-policy"]
        assert resp.headers.get("access-control-allow-origin") == "http://localhost:5173"

        bad_origin = client.get("/health", headers={"Origin": "https://evil.example.com"})
        assert bad_origin.headers.get("access-control-allow-origin") is None


def test_encrypted_pdf_rejected_cleanly(tmp_path: Path) -> None:
    """Verify real password-encrypted PDFs are rejected with HTTP 400."""
    settings = Settings(
        upload_dir=tmp_path / "uploads",
        database_url=f"sqlite:///{(tmp_path / 'sec.db').as_posix()}",
    )
    app.dependency_overrides[get_settings] = lambda: settings
    try:
        doc = pymupdf.open()
        page = doc.new_page()
        page.insert_text((72, 72), "Confidential")
        encrypted_bytes = doc.tobytes(
            encryption=pymupdf.PDF_ENCRYPT_AES_256,
            owner_pw="owner123",
            user_pw="user123",
        )
        doc.close()

        with TestClient(app) as client:
            resp = client.post(
                "/api/v1/resumes/upload",
                files={"file": ("locked.pdf", encrypted_bytes, "application/pdf")},
            )
        assert resp.status_code == 400
        assert "encrypted" in resp.json()["detail"].lower()
    finally:
        app.dependency_overrides.clear()
