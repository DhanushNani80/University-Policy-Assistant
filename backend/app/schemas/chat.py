"""Pydantic schemas for Question Answering and Chat."""
from typing import Optional, List
from pydantic import BaseModel, Field


class ChatRequest(BaseModel):
    """User question payload."""
    question: str = Field(..., min_length=2, max_length=1500, description="The policy question to ask")
    session_id: Optional[str] = Field(default=None, description="Client session identifier")
    top_k: Optional[int] = Field(default=None, ge=1, le=10, description="Optional override for top_k retrieval")


class SourceReference(BaseModel):
    """Traceable citation pointing to an indexed policy document page."""
    citation_id: str = Field(..., description="Unique identifier for the citation (e.g., C1, C2)")
    document_id: str = Field(..., description="Internal document UUID")
    document_name: str = Field(..., description="Original filename of the policy document")
    page_number: int = Field(..., description="Primary 1-based page number")
    page_range: str = Field(..., description="Page range (e.g., 'Page 4' or 'Pages 4-5')")
    excerpt: str = Field(..., description="Exact or highly relevant textual excerpt supporting the claim")
    relevance_score: float = Field(..., description="Cosine similarity score (0.0 - 1.0)")
    chunk_id: Optional[str] = Field(default=None, description="Internal chunk UUID")


class ChatResponse(BaseModel):
    """Grounded answer returned to the user."""
    request_id: str = Field(..., description="Traceability request UUID")
    answer: str = Field(..., description="Synthesized grounded answer or clear abstention message")
    has_sufficient_evidence: bool = Field(..., description="True if answer is supported by retrieved passages")
    sources: List[SourceReference] = Field(default_factory=list, description="Validated source references")
    model_used: str = Field(..., description="LLM model or fallback provider identifier")
    retrieval_count: int = Field(default=0, description="Number of passages retrieved")
