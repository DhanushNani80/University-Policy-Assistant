"""Unit tests for text chunking service."""
import pytest
from app.services.chunking import ChunkingService
from app.services.pdf_processor import ExtractedDocument, ExtractedPage


def test_chunking_preserves_page_metadata():
    chunker = ChunkingService(chunk_size=300, chunk_overlap=50)

    doc = ExtractedDocument(
        document_id="doc-chunk-test",
        original_filename="policy.pdf",
        pages=[
            ExtractedPage(
                page_number=1,
                text="This is paragraph one on page one. It has policy details about enrollment.\n\nThis is paragraph two on page one with more details.",
                method="digital",
                character_count=130,
                word_count=22
            ),
            ExtractedPage(
                page_number=2,
                text="This is a statement on page two describing grading guidelines and policies.",
                method="digital",
                character_count=75,
                word_count=11
            )
        ],
        total_pages=2,
        readable_pages=2,
        primary_method="digital"
    )

    chunks = chunker.chunk_document(doc)
    assert len(chunks) >= 2

    # Check metadata preservation
    for c in chunks:
        assert c.document_id == "doc-chunk-test"
        assert c.original_filename == "policy.pdf"
        assert c.start_page in (1, 2)
        assert c.end_page in (1, 2)
        assert len(c.chunk_text) > 0


def test_chunking_overlap_constraint():
    with pytest.raises(ValueError):
        ChunkingService(chunk_size=100, chunk_overlap=150)
