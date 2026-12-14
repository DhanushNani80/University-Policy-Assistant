"""Unit and integration tests for FastAPI REST API endpoints."""
import pytest
from fastapi.testclient import TestClient
from app.main import app
from app.config import settings

client = TestClient(app)


def test_api_health():
    resp = client.get("/api/health")
    assert resp.status_code == 200
    data = resp.json()
    assert data["status"] == "healthy"
    assert "vector_store" in data
    assert "database" in data
    assert "active_model" in data


def test_api_health_reports_configured_groq_model(monkeypatch):
    monkeypatch.setattr(settings, "LLM_PROVIDER", "groq")
    monkeypatch.setattr(settings, "GROQ_API_KEY", "configured")
    monkeypatch.setattr(settings, "GROQ_MODEL", "custom/groq-model")

    resp = client.get("/api/health")

    assert resp.status_code == 200
    assert resp.json()["active_model"] == "custom/groq-model"


def test_api_health_uses_default_groq_model_when_config_is_blank(monkeypatch):
    monkeypatch.setattr(settings, "LLM_PROVIDER", "groq")
    monkeypatch.setattr(settings, "GROQ_API_KEY", "configured")
    monkeypatch.setattr(settings, "GROQ_MODEL", "")

    resp = client.get("/api/health")

    assert resp.status_code == 200
    assert resp.json()["active_model"] == "openai/gpt-oss-120b"


def test_api_documents_list():
    resp = client.get("/api/documents")
    assert resp.status_code == 200
    data = resp.json()
    assert "total" in data
    assert "indexed_count" in data
    assert isinstance(data["documents"], list)


def test_api_chat_ask_validation():
    # Query too short
    resp = client.post("/api/chat/ask", json={"question": "a"})
    assert resp.status_code == 422 or resp.status_code == 400

    # Normal query
    resp = client.post("/api/chat/ask", json={"question": "What are the rules regarding student attendance?"})
    assert resp.status_code == 200
    data = resp.json()
    assert "answer" in data
    assert "has_sufficient_evidence" in data
    assert "sources" in data
    assert "request_id" in data
