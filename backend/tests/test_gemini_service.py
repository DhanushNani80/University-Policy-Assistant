from types import SimpleNamespace

from app.services.gemini_service import GeminiService
from app.services.retrieval import RetrievedChunk, RetrievalResult


def test_primary_retries_then_backup_model_succeeds(monkeypatch):
    service = GeminiService()
    service.primary_model = "gemini-primary-flash"
    calls = []
    monkeypatch.setattr("app.services.gemini_service.settings.GEMINI_BACKUP_MODEL", "gemini-backup-flash")

    class FakeModels:
        def generate_content(self, *, model, contents, config):
            calls.append(model)
            if model == "gemini-primary-flash":
                raise RuntimeError("503 UNAVAILABLE")
            return SimpleNamespace(text="Eligible wards receive the concession. [C1]")

    service._client = SimpleNamespace(models=FakeModels())
    monkeypatch.setattr("app.services.gemini_service.time.sleep", lambda _delay: None)

    chunk = RetrievedChunk(
        citation_id="C1",
        chunk_id="chunk-1",
        document_id="policy-1",
        document_name="fee-policy.pdf",
        start_page=1,
        end_page=1,
        chunk_text="Eligible wards receive the concession.",
        similarity_score=0.9,
    )
    retrieval = RetrievalResult(
        query="Who is eligible?",
        chunks=[chunk],
        formatted_context="[C1] Eligible wards receive the concession.",
        has_evidence=True,
        max_score=0.9,
        document_count=1,
    )

    answer, sufficient, model_used = service.generate_grounded_answer("Who is eligible?", retrieval)

    assert answer == "Eligible wards receive the concession. [C1]"
    assert sufficient is True
    assert model_used == "gemini-backup-flash"
    assert calls == ["gemini-primary-flash"] * 3 + ["gemini-backup-flash"]