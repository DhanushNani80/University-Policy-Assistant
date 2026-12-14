"""Unit tests for Citation Verification Service."""
import pytest
from app.services.citation_service import CitationService
from app.services.retrieval import RetrievedChunk


def test_validate_citations_with_explicit_tags():
    service = CitationService()

    retrieved = [
        RetrievedChunk(
            citation_id="C1",
            chunk_id="chunk-1",
            document_id="doc-1",
            document_name="academic_regulations_2025.pdf",
            start_page=1,
            end_page=1,
            chunk_text="Students must maintain 75% attendance to write semester examinations.",
            similarity_score=0.89
        ),
        RetrievedChunk(
            citation_id="C2",
            chunk_id="chunk-2",
            document_id="doc-1",
            document_name="academic_regulations_2025.pdf",
            start_page=2,
            end_page=2,
            chunk_text="Academic probation occurs when SGPA falls below 2.0.",
            similarity_score=0.75
        )
    ]

    answer = "The attendance requirement is 75% as stated in [C1]."
    citations = service.validate_citations(answer, retrieved)

    assert len(citations) == 1
    assert citations[0].citation_id == "C1"
    assert citations[0].document_name == "academic_regulations_2025.pdf"
    assert citations[0].page_number == 1
    assert "75% attendance" in citations[0].excerpt


def test_validate_citations_ignores_hallucinated_tags():
    service = CitationService()

    retrieved = [
        RetrievedChunk(
            citation_id="C1",
            chunk_id="chunk-1",
            document_id="doc-1",
            document_name="academic_regulations_2025.pdf",
            start_page=1,
            end_page=1,
            chunk_text="Students must maintain 75% attendance.",
            similarity_score=0.85
        )
    ]

    # Model tried to hallucinate [C99] which does not exist in retrieved sources
    answer = "Students must wear formal suits [C99]."
    citations = service.validate_citations(answer, retrieved)

    # C99 must not be validated as a citation
    c_ids = [c.citation_id for c in citations]
    assert "C99" not in c_ids
