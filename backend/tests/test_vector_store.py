"""Unit tests for FAISS Vector Store."""
import pytest
import numpy as np
from app.services.vector_store import VectorStore
from app.database.models import DocumentRecord, ChunkRecord


def test_vector_store_add_and_search(temp_env):
    db = temp_env["db"]
    store = temp_env["vector_store"]

    # Register document
    doc = DocumentRecord(
        document_id="doc-vec-test",
        original_filename="policy.pdf",
        stored_filename="stored.pdf",
        content_hash="vec_hash",
        file_path="/path/policy.pdf",
        file_size_bytes=1000,
        upload_timestamp="2026-10-11T12:00:00Z",
        processing_status="INDEXED"
    )
    db.create_document(doc)

    chunks = [
        ChunkRecord(chunk_id="c1", document_id="doc-vec-test", chunk_text="Attendance rules", start_page=1, end_page=1, chunk_sequence=1),
        ChunkRecord(chunk_id="c2", document_id="doc-vec-test", chunk_text="Hostel rules", start_page=2, end_page=2, chunk_sequence=2)
    ]
    db.insert_chunks(chunks)

    # Fake normalized embeddings (dimension=384)
    dim = store.dimension
    v1 = np.zeros(dim, dtype=np.float32)
    v1[0] = 1.0  # Unit vector along axis 0
    v2 = np.zeros(dim, dtype=np.float32)
    v2[1] = 1.0  # Unit vector along axis 1
    embeddings = np.stack([v1, v2])

    # Insert into vector store
    store.add_document_vectors("doc-vec-test", chunks, embeddings)
    assert store.index.ntotal == 2

    # Query matching v1
    q1 = np.zeros((1, dim), dtype=np.float32)
    q1[0, 0] = 1.0
    results = store.search(q1, top_k=2)

    assert len(results) >= 1
    top_chunk_id, top_score = results[0]
    assert top_chunk_id == "c1"
    assert round(top_score, 2) == 1.0
