"""Integration tests for the end-to-end RAG pipeline."""
import pytest
from pathlib import Path
from app.services.rag_pipeline import rag_pipeline
from app.database.sqlite_db import db
from app.services.vector_store import vector_store


def test_rag_ingest_and_grounded_answer(sample_pdf_dir):
    pdf_path = sample_pdf_dir / "academic_regulations_2025.pdf"
    doc_id = "test-rag-academic-doc"

    # 1. Ingest document
    success = rag_pipeline.ingest_document(
        pdf_path=pdf_path,
        document_id=doc_id,
        original_filename="academic_regulations_2025.pdf"
    )
    assert success is True

    doc_record = db.get_document(doc_id)
    assert doc_record.processing_status == "INDEXED"
    assert doc_record.page_count == 2
    assert doc_record.chunk_count > 0

    # 2. Ask Answerable Question
    resp = rag_pipeline.answer_question("What is the minimum attendance percentage required for semester exams?")
    assert resp.has_sufficient_evidence is True
    assert "75%" in resp.answer or "attendance" in resp.answer.lower()
    assert len(resp.sources) > 0
    assert resp.sources[0].document_name == "academic_regulations_2025.pdf"
    assert resp.sources[0].page_number == 1

    # 3. Ask Unanswerable / Out-of-domain Question
    unanswerable_resp = rag_pipeline.answer_question("What are the regulations regarding personal helicopter parking?")
    assert unanswerable_resp.has_sufficient_evidence is False
    assert "cannot establish an answer" in unanswerable_resp.answer.lower()
    assert len(unanswerable_resp.sources) == 0

    # 4. Clean up
    vector_store.delete_document_vectors(doc_id)
    db.delete_document(doc_id)
