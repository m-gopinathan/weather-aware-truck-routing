"""Smoke test for Django/DRF scaffold and /api/health/."""

from rest_framework.test import APIClient


def test_health_endpoint() -> None:
    """GET /api/health/ returns 200 and status ok."""
    client = APIClient()
    response = client.get("/api/health/")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}
