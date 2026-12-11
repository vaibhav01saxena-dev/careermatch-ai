"""Automated tests for the CareerMatch AI FastAPI application."""

from fastapi.testclient import TestClient

from backend.app.main import app

client = TestClient(app)


def test_read_root() -> None:
    """Verify GET / returns application metadata and running status."""
    response = client.get("/")
    assert response.status_code == 200
    assert response.json() == {
        "name": "CareerMatch AI",
        "version": "1.0.0",
        "status": "running",
        "demo_mode": False,
    }


def test_health_check() -> None:
    """Verify GET /health returns healthy and operational status."""
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {
        "status": "healthy",
        "api_status": "operational",
        "demo_mode": False,
    }
