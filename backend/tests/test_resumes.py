"""Automated tests for the Resume PDF Ingestion System."""

from pathlib import Path

import pymupdf
import pytest
from fastapi.testclient import TestClient

from backend.app.core.config import Settings, get_settings
from backend.app.main import app
from backend.app.services.storage import (
    generate_safe_filename,
    resolve_safe_upload_path,
    sanitize_original_filename,
)


def _build_pdf_bytes(page_texts: list[str]) -> bytes:
    """Create an in-memory PDF with one page per entry in page_texts."""
    doc = pymupdf.open()
    try:
        for text in page_texts:
            page = doc.new_page()
            if text:
                page.insert_text((72, 72), text)
        return doc.tobytes()
    finally:
        doc.close()


@pytest.fixture()
def test_client(tmp_path: Path):
    """Provide a TestClient configured with an isolated temporary upload directory."""
    upload_dir = tmp_path / "uploads"
    custom_settings = Settings(
        upload_dir=upload_dir,
        database_url=f"sqlite:///{(tmp_path / 'test.db').as_posix()}",
    )
    app.dependency_overrides[get_settings] = lambda: custom_settings
    try:
        with TestClient(app) as client:
            yield client, upload_dir, custom_settings
    finally:
        app.dependency_overrides.clear()


def test_valid_single_page_pdf_upload_and_extraction(test_client) -> None:
    """Verify valid PDF upload stores file safely and extracts text."""
    client, upload_dir, _ = test_client
    pdf_bytes = _build_pdf_bytes(["Jane Doe - Senior Python Engineer"])

    response = client.post(
        "/api/v1/resumes/upload",
        files={"file": ("resume.pdf", pdf_bytes, "application/pdf")},
    )

    assert response.status_code == 200
    data = response.json()
    assert data["original_filename"] == "resume.pdf"
    assert data["status"] == "ready"
    assert data["total_pages"] == 1
    assert "Jane Doe - Senior Python Engineer" in data["extracted_text"]
    assert len(data["pages"]) == 1
    assert data["pages"][0]["page_number"] == 1
    assert data["pages"][0]["has_text"] is True
    assert data["error"] is None

    # Verify stored file uses document_id, not original filename, and no temp files remain.
    stored_files = list(upload_dir.iterdir())
    assert len(stored_files) == 1
    assert stored_files[0].name == f"{data['document_id']}.pdf"
    # Ensure server filesystem path is never exposed in the API response.
    assert str(upload_dir) not in response.text


def test_multipage_pdf_preserves_one_based_page_numbers(test_client) -> None:
    """Verify multi-page PDFs keep separate page-wise text with 1-based numbering."""
    client, _, _ = test_client
    pdf_bytes = _build_pdf_bytes(
        [
            "Page one: Summary",
            "Page two: Experience",
            "Page three: Education",
        ]
    )

    response = client.post(
        "/api/v1/resumes/upload",
        files={"file": ("multi.pdf", pdf_bytes, "application/pdf")},
    )

    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "ready"
    assert data["total_pages"] == 3
    assert [p["page_number"] for p in data["pages"]] == [1, 2, 3]
    assert "Page one: Summary" in data["pages"][0]["text"]
    assert "Page two: Experience" in data["pages"][1]["text"]
    assert "Page three: Education" in data["pages"][2]["text"]


def test_empty_file_rejected(test_client) -> None:
    """Verify 0-byte PDF upload is rejected."""
    client, upload_dir, _ = test_client

    response = client.post(
        "/api/v1/resumes/upload",
        files={"file": ("empty.pdf", b"", "application/pdf")},
    )

    assert response.status_code == 400
    assert "empty" in response.json()["detail"].lower()
    assert not upload_dir.exists() or list(upload_dir.iterdir()) == []


def test_invalid_file_extension_rejected(test_client) -> None:
    """Verify non-PDF file extensions are rejected."""
    client, _, _ = test_client

    response = client.post(
        "/api/v1/resumes/upload",
        files={"file": ("resume.txt", b"Plain text resume", "text/plain")},
    )

    assert response.status_code == 400
    assert "only pdf" in response.json()["detail"].lower()


def test_invalid_pdf_signature_rejected(test_client) -> None:
    """Verify a non-PDF payload disguised with .pdf extension is rejected."""
    client, _, _ = test_client

    response = client.post(
        "/api/v1/resumes/upload",
        files={"file": ("fake.pdf", b"NOT_A_PDF_HEADER", "application/pdf")},
    )

    assert response.status_code == 400
    assert "signature" in response.json()["detail"].lower()


def test_corrupted_pdf_rejected(test_client) -> None:
    """Verify a corrupted PDF with valid %PDF- header is rejected cleanly."""
    client, upload_dir, _ = test_client
    corrupted_bytes = b"%PDF-1.4\n%%corrupted-binary-garbage\x00\xff\xfe"

    response = client.post(
        "/api/v1/resumes/upload",
        files={"file": ("corrupted.pdf", corrupted_bytes, "application/pdf")},
    )

    assert response.status_code == 400
    assert "corrupted" in response.json()["detail"].lower()
    assert not upload_dir.exists() or list(upload_dir.iterdir()) == []


def test_file_size_limit_enforced(tmp_path: Path) -> None:
    """Verify files exceeding max_file_size_bytes are rejected with HTTP 413."""
    upload_dir = tmp_path / "uploads"
    small_limit_settings = Settings(
        upload_dir=upload_dir,
        database_url=f"sqlite:///{(tmp_path / 'test.db').as_posix()}",
        max_file_size_bytes=500,  # 500 bytes for test
    )
    app.dependency_overrides[get_settings] = lambda: small_limit_settings
    try:
        pdf_bytes = _build_pdf_bytes(["A" * 2000])
        assert len(pdf_bytes) > 500

        with TestClient(app) as client:
            response = client.post(
                "/api/v1/resumes/upload",
                files={"file": ("large.pdf", pdf_bytes, "application/pdf")},
            )

        assert response.status_code == 413
        assert "maximum allowed size" in response.json()["detail"].lower()
    finally:
        app.dependency_overrides.clear()


def test_page_count_limit_enforced(test_client) -> None:
    """Verify PDFs exceeding max_page_count (20 pages) are rejected."""
    client, upload_dir, _ = test_client
    pdf_bytes = _build_pdf_bytes([f"Page {i}" for i in range(1, 22)])  # 21 pages

    response = client.post(
        "/api/v1/resumes/upload",
        files={"file": ("too_many_pages.pdf", pdf_bytes, "application/pdf")},
    )

    assert response.status_code == 400
    assert "20 pages" in response.json()["detail"].lower()
    assert not upload_dir.exists() or list(upload_dir.iterdir()) == []


def test_pdf_with_no_extractable_text(test_client) -> None:
    """Verify blank/scanned PDFs without text return a clear non-OCR message."""
    client, _, _ = test_client
    blank_pdf_bytes = _build_pdf_bytes(["", ""])

    response = client.post(
        "/api/v1/resumes/upload",
        files={"file": ("scanned.pdf", blank_pdf_bytes, "application/pdf")},
    )

    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "ready"
    assert data["total_pages"] == 2
    assert data["extracted_text"] == ""
    assert all(p["has_text"] is False for p in data["pages"])
    assert data["message"] is not None
    assert "no extractable text" in data["message"].lower()


def test_safe_filename_generation_and_path_traversal_prevention(test_client) -> None:
    """Verify path traversal in uploaded filenames is neutralized."""
    client, upload_dir, _ = test_client
    pdf_bytes = _build_pdf_bytes(["Safe storage test"])

    response = client.post(
        "/api/v1/resumes/upload",
        files={"file": ("../../etc/evil\\resume.pdf", pdf_bytes, "application/pdf")},
    )

    assert response.status_code == 200
    data = response.json()
    assert data["original_filename"] == "resume.pdf"
    stored_files = list(upload_dir.iterdir())
    assert len(stored_files) == 1
    assert stored_files[0].name == f"{data['document_id']}.pdf"

    # Direct unit checks on storage helpers
    assert sanitize_original_filename("../../bad/path/cv.pdf") == "cv.pdf"
    assert generate_safe_filename("abc-123", "pdf") == "abc-123.pdf"
    with pytest.raises(ValueError):
        resolve_safe_upload_path(upload_dir, "../escape.pdf")
