"""Pydantic schemas for Document Management."""
from datetime import datetime
from enum import Enum
from typing import Optional, List
from pydantic import BaseModel, Field, ConfigDict


class DocumentStatus(str, Enum):
    """Lifecycle statuses for policy documents."""
    UPLOADED = "UPLOADED"
    PROCESSING = "PROCESSING"
    INDEXED = "INDEXED"
    FAILED = "FAILED"


class DocumentBase(BaseModel):
    original_filename: str
    file_size_bytes: int


class DocumentResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    document_id: str
    original_filename: str
    content_hash: str
    upload_timestamp: datetime
    processing_status: DocumentStatus
    page_count: int = 0
    chunk_count: int = 0
    extraction_method: Optional[str] = None
    error_message: Optional[str] = None
    file_size_bytes: int = 0
    updated_timestamp: datetime


class DocumentListResponse(BaseModel):
    total: int
    indexed_count: int
    documents: List[DocumentResponse]


class DocumentStatusResponse(BaseModel):
    document_id: str
    status: DocumentStatus
    page_count: int = 0
    chunk_count: int = 0
    error_message: Optional[str] = None


class ChunkResponse(BaseModel):
    chunk_id: str
    document_id: str
    chunk_text: str
    start_page: int
    end_page: int
    chunk_sequence: int
    metadata: Optional[dict] = None
    created_at: datetime
