"""Database entity representations for University Policy Assistant."""
from dataclasses import dataclass
from typing import Optional


@dataclass
class DocumentRecord:
    document_id: str
    original_filename: str
    stored_filename: str
    content_hash: str
    file_path: str
    file_size_bytes: int
    upload_timestamp: str
    processing_status: str
    page_count: int = 0
    chunk_count: int = 0
    extraction_method: Optional[str] = None
    error_message: Optional[str] = None
    indexing_config: Optional[str] = None
    updated_timestamp: Optional[str] = None


@dataclass
class ChunkRecord:
    chunk_id: str
    document_id: str
    chunk_text: str
    start_page: int
    end_page: int
    chunk_sequence: int
    metadata_json: Optional[str] = None
    created_at: Optional[str] = None


@dataclass
class VectorMappingRecord:
    vector_id: int
    chunk_id: str
    document_id: str
    is_active: int = 1
