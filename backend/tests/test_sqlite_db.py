"""Unit tests for SQLite database manager."""
import pytest
from app.database.models import DocumentRecord, ChunkRecord, VectorMappingRecord


def test_document_crud(temp_env):
    db = temp_env["db"]

    doc = DocumentRecord(
        document_id="doc-123",
        original_filename="rules.pdf",
        stored_filename="doc-123_rules.pdf",
        content_hash="abc123hash",
        file_path="/path/to/rules.pdf",
        file_size_bytes=1024,
        upload_timestamp="2026-10-11T12:00:00Z",
        processing_status="PROCESSING"
    )

    # Create
    db.create_document(doc)

    # Get by ID
    retrieved = db.get_document("doc-123")
    assert retrieved is not None
    assert retrieved.original_filename == "rules.pdf"
    assert retrieved.processing_status == "PROCESSING"

    # Get by Hash
    by_hash = db.get_document_by_content_hash("abc123hash")
    assert by_hash is not None
    assert by_hash.document_id == "doc-123"

    # Update status
    db.update_document_status("doc-123", status="INDEXED", page_count=5, chunk_count=10)
    updated = db.get_document("doc-123")
    assert updated.processing_status == "INDEXED"
    assert updated.page_count == 5
    assert updated.chunk_count == 10

    # Delete
    deleted = db.delete_document("doc-123")
    assert deleted is True
    assert db.get_document("doc-123") is None


def test_chunks_and_vector_mappings(temp_env):
    db = temp_env["db"]

    # Register doc first (foreign key constraint)
    doc = DocumentRecord(
        document_id="doc-chunks",
        original_filename="handbook.pdf",
        stored_filename="doc-chunks_handbook.pdf",
        content_hash="def456hash",
        file_path="/path/handbook.pdf",
        file_size_bytes=2048,
        upload_timestamp="2026-10-11T12:00:00Z",
        processing_status="INDEXED"
    )
    db.create_document(doc)

    # Insert Chunks
    chunks = [
        ChunkRecord(
            chunk_id="chunk-1",
            document_id="doc-chunks",
            chunk_text="Section 1 details",
            start_page=1,
            end_page=1,
            chunk_sequence=1
        ),
        ChunkRecord(
            chunk_id="chunk-2",
            document_id="doc-chunks",
            chunk_text="Section 2 details",
            start_page=2,
            end_page=2,
            chunk_sequence=2
        )
    ]
    db.insert_chunks(chunks)

    stored_chunks = db.get_chunks_for_document("doc-chunks")
    assert len(stored_chunks) == 2

    # Vector Mappings
    mappings = [
        VectorMappingRecord(vector_id=0, chunk_id="chunk-1", document_id="doc-chunks", is_active=1),
        VectorMappingRecord(vector_id=1, chunk_id="chunk-2", document_id="doc-chunks", is_active=1),
    ]
    db.insert_vector_mappings(mappings)

    # Verify active lookup
    mapping_0 = db.get_active_vector_mapping(0)
    assert mapping_0 == ("chunk-1", "doc-chunks")

    # Deactivate vectors
    db.deactivate_vectors_for_document("doc-chunks")
    assert db.get_active_vector_mapping(0) is None
