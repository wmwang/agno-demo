"""Tests for sample_workspace/app.py."""

from fastapi.testclient import TestClient

from app import app

client = TestClient(app)


def test_health() -> None:
    res = client.get("/health")
    assert res.status_code == 200
    assert res.json() == {"status": "ok"}


def test_list_items() -> None:
    res = client.get("/items")
    assert res.status_code == 200
    data = res.json()
    assert "items" in data
    assert len(data["items"]) >= 2
