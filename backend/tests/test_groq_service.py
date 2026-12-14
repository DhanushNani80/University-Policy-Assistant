from app.config import settings
from app.services.groq_service import DEFAULT_GROQ_MODEL, GroqService


def test_groq_service_uses_configured_model(monkeypatch):
    monkeypatch.setattr(settings, "GROQ_API_KEY", None)
    monkeypatch.setattr(settings, "GROQ_MODEL", "custom/groq-model")

    service = GroqService()

    assert service.model_name == "custom/groq-model"


def test_groq_service_defaults_to_available_model_when_unset(monkeypatch):
    monkeypatch.setattr(settings, "GROQ_API_KEY", None)
    monkeypatch.setattr(settings, "GROQ_MODEL", "")

    service = GroqService()

    assert service.model_name == DEFAULT_GROQ_MODEL == "openai/gpt-oss-120b"
