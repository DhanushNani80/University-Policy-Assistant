# Chat and question answering API endpoints.
import logging
from fastapi import APIRouter, HTTPException
from app.schemas.chat import ChatRequest, ChatResponse
from app.services.rag_pipeline import rag_pipeline
from app.config import settings

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/chat", tags=["Chat"])


@router.post("/ask", response_model=ChatResponse)
def ask_question(request: ChatRequest):
    """Answer a university policy question using Retrieval-Augmented Generation."""
    # Verify the selected LLM provider is configured before proceeding
    if not settings.is_provider_available:
        raise HTTPException(
            status_code=503,
            detail="LLM provider API key not configured. Set the appropriate key (e.g., GEMINI_API_KEY or ANTHROPIC_API_KEY) in backend/.env.",
        )
    try:
        logger.info(
            "Received question (session_id=%s top_k=%s): %s",
            request.session_id,
            request.top_k,
            request.question,
        )
        response = rag_pipeline.answer_question(
            question=request.question,
            session_id=request.session_id,
            top_k=request.top_k,
        )
        logger.info(
            "Answered request_id=%s model=%s retrieval_count=%s sufficient=%s",
            response.request_id,
            response.model_used,
            response.retrieval_count,
            response.has_sufficient_evidence,
        )
        return response
    except ValueError as e:
        # Input validation error (too short, empty, etc.)
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        logger.exception("Unexpected error occurred while processing question.")
        raise HTTPException(
            status_code=500,
            detail=f"{type(e).__name__}: {str(e)}"
        )
