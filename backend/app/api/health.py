"""Health check and system diagnostics endpoint."""
from fastapi import APIRouter
from app.config import DEFAULT_GROQ_MODEL, settings
from app.database.sqlite_db import db
from app.services.vector_store import vector_store
from app.services.ocr_service import ocr_service

router = APIRouter(prefix="/health", tags=["Health"])


@router.get("")
def get_health():
    """Returns application health and subsystem statuses without exposing sensitive credentials."""
    all_docs = db.get_all_documents()
    indexed_docs = sum(1 for d in all_docs if d.processing_status == "INDEXED")

    provider = settings.LLM_PROVIDER.lower()
    active_model = ""
    provider_status = "disconnected"
    provider_error = None
    if provider == "gemini" and settings.is_gemini_available:
        active_model = settings.GEMINI_MODEL or "Gemini"
        provider_status = "connected"
    elif provider == "anthropic" and settings.is_claude_available:
        active_model = settings.ANTHROPIC_MODEL
        provider_status = "connected"
    elif provider == "groq" and settings.is_groq_available:
        active_model = settings.GROQ_MODEL or DEFAULT_GROQ_MODEL
        provider_status = "connected"
    elif provider == "ollama":
        active_model = settings.OLLAMA_MODEL
        try:
            from app.services.ollama_service import ollama_service
            ollama_service.check_connection()
            provider_status = "connected"
        except Exception as exc:
            provider_status = "disconnected"
            provider_error = str(exc)

    return {
        "status": "healthy",
        "service": "University Policy Assistant",
        "version": "1.0.0",
        "provider": provider,
        "model": active_model,
        "provider_status": provider_status,
        "provider_error": provider_error,
        "database": {
            "connected": True,
            "total_documents": len(all_docs),
            "indexed_documents": indexed_docs
        },
        "vector_store": {
            "total_vectors": vector_store.index.ntotal,
            "dimension": vector_store.dimension
        },
        "embedding_model": settings.EMBEDDING_MODEL_NAME,
        "ocr_available": ocr_service.is_available,
        "claude_available": settings.is_claude_available,
        "active_model": active_model,
    }
