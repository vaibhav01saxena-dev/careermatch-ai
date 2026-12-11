"""Secure file storage utilities for uploaded resumes."""

import os
import re
import tempfile
import uuid
from pathlib import Path

_CONTROL_CHARS_RE = re.compile(r"[\x00-\x1f\x7f]")


def sanitize_original_filename(filename: str | None) -> str:
    """Return a safe display-only basename without directory components."""
    if not filename:
        return "unnamed.pdf"
    # Handle both Windows and POSIX separators regardless of host OS.
    normalized = filename.replace("\\", "/")
    basename = os.path.basename(normalized).strip()
    cleaned = _CONTROL_CHARS_RE.sub("", basename)
    return cleaned or "unnamed.pdf"


def generate_safe_filename(document_id: str, extension: str = ".pdf") -> str:
    """Generate a unique, server-safe filename from a document ID."""
    safe_id = re.sub(r"[^a-zA-Z0-9_-]", "", document_id)
    if not safe_id:
        safe_id = uuid.uuid4().hex
    clean_ext = extension if extension.startswith(".") else f".{extension}"
    return f"{safe_id}{clean_ext.lower()}"


def resolve_safe_upload_path(upload_dir: Path, safe_filename: str) -> Path:
    """Resolve destination path inside upload_dir and guard against traversal."""
    resolved_dir = upload_dir.resolve()
    resolved_dir.mkdir(parents=True, exist_ok=True)
    candidate = (resolved_dir / safe_filename).resolve()
    if candidate.parent != resolved_dir:
        raise ValueError("Invalid destination path outside upload directory.")
    return candidate


def store_validated_pdf(
    content: bytes,
    upload_dir: Path,
    document_id: str,
) -> Path:
    """Write PDF bytes via a temporary file into upload_dir safely."""
    safe_filename = generate_safe_filename(document_id, ".pdf")
    destination = resolve_safe_upload_path(upload_dir, safe_filename)

    tmp_path: Path | None = None
    try:
        with tempfile.NamedTemporaryFile(
            mode="wb",
            dir=destination.parent,
            prefix="tmp_",
            suffix=".pdf",
            delete=False,
        ) as tmp_file:
            tmp_file.write(content)
            tmp_path = Path(tmp_file.name)

        os.replace(tmp_path, destination)
        tmp_path = None
        return destination
    finally:
        if tmp_path is not None and tmp_path.exists():
            tmp_path.unlink(missing_ok=True)
