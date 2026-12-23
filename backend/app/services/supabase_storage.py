"""Private Supabase Storage client for temporary public-mode PDF uploads."""

from __future__ import annotations

import json
import logging
import re
import urllib.error
import urllib.request

from backend.app.core.config import Settings

logger = logging.getLogger(__name__)

_SAFE_SEGMENT_RE = re.compile(r"^[A-Za-z0-9_-]{8,64}$")


def is_supabase_storage_configured(settings: Settings) -> bool:
    """Return True when private Supabase Storage credentials are configured."""
    return bool(
        settings.supabase_url
        and settings.supabase_service_role_key
        and settings.supabase_storage_bucket
    )


def _object_key(session_id: str, document_id: str) -> str:
    if not _SAFE_SEGMENT_RE.match(session_id) or not _SAFE_SEGMENT_RE.match(document_id):
        raise ValueError("Invalid storage key segment.")
    return f"{session_id}/{document_id}.pdf"


def _auth_headers(settings: Settings, content_type: str | None = None) -> dict[str, str]:
    key = settings.supabase_service_role_key.strip()
    headers = {
        "apikey": key,
        "User-Agent": "CareerMatchAI-Backend/1.0",
    }
    # Legacy service_role keys are JWTs (3 dot-separated segments) and also use Bearer.
    # New sb_secret_... keys are NOT JWTs and must only be sent via the apikey header.
    if key.count(".") == 2 and not key.startswith("sb_secret_"):
        headers["Authorization"] = f"Bearer {key}"
    if content_type:
        headers["Content-Type"] = content_type
    return headers


def create_signed_upload_url(
    session_id: str,
    document_id: str,
    settings: Settings,
) -> dict[str, str]:
    """Request a short-lived signed upload URL for private Supabase Storage."""
    key = _object_key(session_id, document_id)
    endpoint = (
        f"{settings.supabase_url}/storage/v1/object/upload/sign/"
        f"{settings.supabase_storage_bucket}/{key}"
    )
    req = urllib.request.Request(
        endpoint,
        data=b"{}",
        headers=_auth_headers(settings, "application/json"),
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=15) as resp:
        payload = json.loads(resp.read().decode("utf-8"))
    raw_url = str(payload.get("url", ""))
    signed_url = (
        raw_url
        if raw_url.startswith("http")
        else f"{settings.supabase_url}/storage/v1{raw_url}"
    )
    return {
        "signed_url": signed_url,
        "token": str(payload.get("token", "")),
        "path": key,
    }


def upload_private_object(
    session_id: str,
    document_id: str,
    content: bytes,
    settings: Settings,
) -> str:
    """Upload validated PDF bytes directly to private Supabase Storage."""
    key = _object_key(session_id, document_id)
    endpoint = (
        f"{settings.supabase_url}/storage/v1/object/"
        f"{settings.supabase_storage_bucket}/{key}"
    )
    headers = _auth_headers(settings, "application/pdf")
    headers["x-upsert"] = "true"
    req = urllib.request.Request(endpoint, data=content, headers=headers, method="POST")
    with urllib.request.urlopen(req, timeout=20) as resp:
        resp.read()
    return key


def download_private_object(
    session_id: str,
    document_id: str,
    settings: Settings,
    max_bytes: int,
) -> bytes:
    """Download a private PDF object from Supabase Storage within max_bytes."""
    key = _object_key(session_id, document_id)
    endpoint = (
        f"{settings.supabase_url}/storage/v1/object/"
        f"{settings.supabase_storage_bucket}/{key}"
    )
    req = urllib.request.Request(
        endpoint,
        headers=_auth_headers(settings),
        method="GET",
    )
    with urllib.request.urlopen(req, timeout=20) as resp:
        data = resp.read(max_bytes + 1)
    return data


def delete_private_object(
    session_id: str,
    document_id: str,
    settings: Settings,
) -> bool:
    """Delete a private PDF object from Supabase Storage, ignoring 404."""
    try:
        key = _object_key(session_id, document_id)
    except ValueError:
        return False
    endpoint = (
        f"{settings.supabase_url}/storage/v1/object/"
        f"{settings.supabase_storage_bucket}/{key}"
    )
    req = urllib.request.Request(
        endpoint,
        headers=_auth_headers(settings),
        method="DELETE",
    )
    try:
        with urllib.request.urlopen(req, timeout=15) as resp:
            resp.read()
        return True
    except urllib.error.HTTPError as exc:
        if exc.code == 404:
            return True
        logger.warning(
            "Failed to delete Supabase Storage object document_id=%s status=%s",
            document_id,
            exc.code,
        )
        return False
    except Exception as exc:
        logger.warning(
            "Failed to delete Supabase Storage object document_id=%s error=%s",
            document_id,
            type(exc).__name__,
        )
        return False
