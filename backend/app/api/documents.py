"""Document management API endpoints."""
import os
import re
import uuid
import hashlib
import logging
from pathlib import Path
from typing import List, Optional
from datetime import datetime, timezone

from fastapi import APIRouter, UploadFile, File, HTTPException, BackgroundTasks, Query, Response
from fastapi.responses import FileResponse

from app.config import settings
from app.database.sqlite_db import db
from app.database.models import DocumentRecord
from app.schemas.documents import (
    DocumentResponse,
    DocumentListResponse,
    DocumentStatusResponse,
    DocumentStatus
)
from app.services.rag_pipeline import rag_pipeline
from app.services.pdf_processor import pdf_processor
from app.services.vector_store import vector_store

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/documents", tags=["Documents"])


def sanitize_filename(filename: str) -> str:
    """Sanitize filename to prevent directory traversal and unsafe characters."""
    clean = re.sub(r"[^\w\s\.-]", "_", filename).strip()
    return clean or "document.pdf"


@router.post("/upload", response_model=DocumentResponse)
async def upload_document(
    background_tasks: BackgroundTasks,
    file: UploadFile = File(...)
):
    """Upload a policy PDF, validate format and size, register in SQLite, and start ingestion."""
    # 1. Validate filename
    raw_filename = file.filename or "unknown.pdf"
    if not raw_filename.lower().endswith(".pdf"):
        raise HTTPException(status_code=400, detail="Only PDF files (.pdf) are supported.")

    safe_name = sanitize_filename(raw_filename)

    # 2. Read contents and validate size
    max_bytes = settings.MAX_UPLOAD_SIZE_MB * 1024 * 1024
    content = await file.read()
    file_size = len(content)

    if file_size == 0:
        raise HTTPException(status_code=400, detail="Uploaded file is empty.")

    if file_size > max_bytes:
        raise HTTPException(
            status_code=400,
            detail=f"File exceeds maximum allowed size of {settings.MAX_UPLOAD_SIZE_MB}MB."
        )

    # 3. Validate PDF magic bytes
    if not content.startswith(b"%PDF-"):
        raise HTTPException(status_code=400, detail="File is not a valid PDF (invalid magic header).")

    # 4. Content Hash for duplicate detection
    content_hash = hashlib.sha256(content).hexdigest()
    existing_doc = db.get_document_by_content_hash(content_hash)
    if existing_doc and existing_doc.processing_status == "INDEXED":
        # Return existing indexed document
        return DocumentResponse(
            document_id=existing_doc.document_id,
            original_filename=existing_doc.original_filename,
            content_hash=existing_doc.content_hash,
            upload_timestamp=datetime.fromisoformat(existing_doc.upload_timestamp),
            processing_status=DocumentStatus(existing_doc.processing_status),
            page_count=existing_doc.page_count,
            chunk_count=existing_doc.chunk_count,
            extraction_method=existing_doc.extraction_method,
            error_message=existing_doc.error_message,
            file_size_bytes=existing_doc.file_size_bytes,
            updated_timestamp=datetime.fromisoformat(existing_doc.updated_timestamp)
        )

    # 5. Save file safely
    doc_id = str(uuid.uuid4())
    stored_filename = f"{doc_id}_{safe_name}"
    storage_dir = settings.abs_document_storage_dir
    file_path = storage_dir / stored_filename

    try:
        with open(file_path, "wb") as f:
            f.write(content)
    except Exception as e:
        logger.error(f"Failed to write file to disk: {str(e)}")
        raise HTTPException(status_code=500, detail="Failed to store uploaded file.")

    # 6. Register in SQLite
    now_str = datetime.now(timezone.utc).isoformat()
    doc_record = DocumentRecord(
        document_id=doc_id,
        original_filename=safe_name,
        stored_filename=stored_filename,
        content_hash=content_hash,
        file_path=str(file_path),
        file_size_bytes=file_size,
        upload_timestamp=now_str,
        processing_status="PROCESSING",
        page_count=0,
        chunk_count=0,
        updated_timestamp=now_str
    )
    db.create_document(doc_record)

    # 7. Start background ingestion
    background_tasks.add_task(
        rag_pipeline.ingest_document,
        pdf_path=file_path,
        document_id=doc_id,
        original_filename=safe_name
    )

    return DocumentResponse(
        document_id=doc_id,
        original_filename=safe_name,
        content_hash=content_hash,
        upload_timestamp=datetime.fromisoformat(now_str),
        processing_status=DocumentStatus.PROCESSING,
        page_count=0,
        chunk_count=0,
        file_size_bytes=file_size,
        updated_timestamp=datetime.fromisoformat(now_str)
    )


@router.get("", response_model=DocumentListResponse)
def list_documents():
    """List all registered university policy documents and their processing status."""
    records = db.get_all_documents()
    items = []
    indexed_count = 0
    for r in records:
        if r.processing_status == "INDEXED":
            indexed_count += 1
        items.append(DocumentResponse(
            document_id=r.document_id,
            original_filename=r.original_filename,
            content_hash=r.content_hash,
            upload_timestamp=datetime.fromisoformat(r.upload_timestamp),
            processing_status=DocumentStatus(r.processing_status),
            page_count=r.page_count,
            chunk_count=r.chunk_count,
            extraction_method=r.extraction_method,
            error_message=r.error_message,
            file_size_bytes=r.file_size_bytes,
            updated_timestamp=datetime.fromisoformat(r.updated_timestamp)
        ))
    return DocumentListResponse(
        total=len(items),
        indexed_count=indexed_count,
        documents=items
    )


@router.get("/{document_id}", response_model=DocumentResponse)
def get_document(document_id: str):
    """Retrieve metadata for a specific document."""
    doc = db.get_document(document_id)
    if not doc:
        raise HTTPException(status_code=404, detail="Document not found.")

    return DocumentResponse(
        document_id=doc.document_id,
        original_filename=doc.original_filename,
        content_hash=doc.content_hash,
        upload_timestamp=datetime.fromisoformat(doc.upload_timestamp),
        processing_status=DocumentStatus(doc.processing_status),
        page_count=doc.page_count,
        chunk_count=doc.chunk_count,
        extraction_method=doc.extraction_method,
        error_message=doc.error_message,
        file_size_bytes=doc.file_size_bytes,
        updated_timestamp=datetime.fromisoformat(doc.updated_timestamp)
    )


@router.get("/{document_id}/status", response_model=DocumentStatusResponse)
def get_document_status(document_id: str):
    """Polling endpoint for document ingestion status."""
    doc = db.get_document(document_id)
    if not doc:
        raise HTTPException(status_code=404, detail="Document not found.")

    return DocumentStatusResponse(
        document_id=doc.document_id,
        status=DocumentStatus(doc.processing_status),
        page_count=doc.page_count,
        chunk_count=doc.chunk_count,
        error_message=doc.error_message
    )


@router.post("/{document_id}/reprocess", response_model=DocumentStatusResponse)
def reprocess_document(document_id: str, background_tasks: BackgroundTasks):
    """Reprocess an existing document (e.g. after a failure or configuration change)."""
    doc = db.get_document(document_id)
    if not doc:
        raise HTTPException(status_code=404, detail="Document not found.")

    file_path = Path(doc.file_path)
    if not file_path.exists():
        raise HTTPException(status_code=404, detail="Source PDF file is missing on storage.")

    db.update_document_status(document_id, status="PROCESSING", error_message=None)

    background_tasks.add_task(
        rag_pipeline.ingest_document,
        pdf_path=file_path,
        document_id=document_id,
        original_filename=doc.original_filename
    )

    return DocumentStatusResponse(
        document_id=document_id,
        status=DocumentStatus.PROCESSING,
        page_count=doc.page_count,
        chunk_count=doc.chunk_count
    )


@router.delete("/{document_id}")
def delete_document(document_id: str):
    """Delete a document and immediately rebuild the vector index to prevent stale retrieval."""
    doc = db.get_document(document_id)
    if not doc:
        raise HTTPException(status_code=404, detail="Document not found.")

    # 1. Remove from SQLite & FAISS
    vector_store.delete_document_vectors(document_id)
    db.delete_document(document_id)

    # 2. Remove physical file
    file_path = Path(doc.file_path)
    if file_path.exists():
        try:
            file_path.unlink()
        except Exception as e:
            logger.warning(f"Failed to delete stored file {file_path}: {str(e)}")

    return {
        "status": "success",
        "message": f"Document '{doc.original_filename}' and its vector embeddings have been deleted.",
        "document_id": document_id
    }


@router.get("/{document_id}/pages/{page_number}")
def get_document_page(
    document_id: str,
    page_number: int,
    download: bool = Query(default=False, description="Set to true to download original PDF")
):
    """Controlled access to view rendered page image or download original PDF."""
    doc = db.get_document(document_id)
    if not doc:
        raise HTTPException(status_code=404, detail="Document not found.")

    file_path = Path(doc.file_path)
    if not file_path.exists():
        raise HTTPException(status_code=404, detail="Underlying PDF file not found on disk.")

    if download:
        return FileResponse(
            path=str(file_path),
            filename=doc.original_filename,
            media_type="application/pdf"
        )

    # Render PNG image of requested page
    try:
        png_bytes = pdf_processor.render_page_image(file_path, page_number)
        return Response(content=png_bytes, media_type="image/png")
    except IndexError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        logger.error(f"Failed to render page {page_number} for {document_id}: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Failed to render document page: {str(e)}")
