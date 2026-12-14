"""Seed and repair sample university policy documents on application startup."""
import hashlib
import logging
import shutil
import uuid
from datetime import datetime, timezone
from pathlib import Path

from app.config import BACKEND_DIR, settings
from app.database.models import DocumentRecord
from app.database.sqlite_db import db
from app.services.rag_pipeline import rag_pipeline

logger = logging.getLogger(__name__)

SAMPLE_DIR = BACKEND_DIR / "data" / "sample_policies"
SEED_FILENAMES = [
    "academic_regulations_2025.pdf",
    "hostel_code_of_conduct.pdf",
    "scholarship_guidelines_2025.pdf",
    "student_code_of_conduct.pdf",
]


def _ensure_sample_pdfs_exist() -> None:
    """Regenerate sample PDFs if any expected file is missing."""
    missing = [name for name in SEED_FILENAMES if not (SAMPLE_DIR / name).exists()]
    if not missing:
        return
    logger.info(f"Generating missing sample policy PDFs: {missing}")
    try:
        from data.generate_sample_pdfs import (
            create_academic_regulations_pdf,
            create_hostel_regulations_pdf,
            create_scholarship_guidelines_pdf,
            create_student_code_of_conduct_pdf,
        )
        create_academic_regulations_pdf()
        create_hostel_regulations_pdf()
        create_scholarship_guidelines_pdf()
        create_student_code_of_conduct_pdf()
    except Exception:
        # Fallback: import by file path if package import fails
        import importlib.util
        gen_path = BACKEND_DIR / "data" / "generate_sample_pdfs.py"
        spec = importlib.util.spec_from_file_location("generate_sample_pdfs", gen_path)
        mod = importlib.util.module_from_spec(spec)
        assert spec.loader is not None
        spec.loader.exec_module(mod)
        mod.create_academic_regulations_pdf()
        mod.create_hostel_regulations_pdf()
        mod.create_scholarship_guidelines_pdf()
        mod.create_student_code_of_conduct_pdf()


def _content_hash(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _find_document_by_filename(filename: str):
    docs = db.get_all_documents()
    for doc in docs:
        if doc.original_filename == filename:
            return doc
    return None


def seed_sample_documents() -> None:
    """Ensure demo policy PDFs are indexed so Q&A works out of the box."""
    try:
        _ensure_sample_pdfs_exist()
    except Exception as exc:
        logger.warning(f"Could not generate sample PDFs: {exc}")
        return

    storage_dir = settings.abs_document_storage_dir

    for filename in SEED_FILENAMES:
        src = SAMPLE_DIR / filename
        if not src.exists():
            logger.warning(f"Sample policy missing, skipping seed: {filename}")
            continue

        existing = _find_document_by_filename(filename)
        file_hash = _content_hash(src)

        if existing and existing.processing_status == "INDEXED" and existing.content_hash == file_hash:
            continue

        # Copy into document storage and (re)ingest
        if existing:
            document_id = existing.document_id
            dest = Path(existing.file_path)
            if not dest.exists() or existing.content_hash != file_hash:
                dest = storage_dir / existing.stored_filename
                shutil.copy2(src, dest)
                db.update_document_status(document_id, status="PROCESSING", error_message=None)
                # Refresh hash/path fields via direct update if available
                try:
                    with db.get_connection() as conn:
                        conn.execute(
                            """
                            UPDATE documents
                            SET content_hash = ?, file_path = ?, file_size_bytes = ?, updated_timestamp = ?
                            WHERE document_id = ?
                            """,
                            (
                                file_hash,
                                str(dest),
                                dest.stat().st_size,
                                datetime.now(timezone.utc).isoformat(),
                                document_id,
                            ),
                        )
                except Exception as exc:
                    logger.debug(f"Hash refresh skipped: {exc}")
            else:
                dest = Path(existing.file_path)
            logger.info(f"Re-indexing sample document: {filename}")
            rag_pipeline.ingest_document(dest, document_id, filename)
        else:
            document_id = str(uuid.uuid4())
            stored_name = f"{document_id}_{filename}"
            dest = storage_dir / stored_name
            shutil.copy2(src, dest)
            now = datetime.now(timezone.utc).isoformat()
            db.create_document(
                DocumentRecord(
                    document_id=document_id,
                    original_filename=filename,
                    stored_filename=stored_name,
                    content_hash=file_hash,
                    file_path=str(dest),
                    file_size_bytes=dest.stat().st_size,
                    upload_timestamp=now,
                    processing_status="PROCESSING",
                    updated_timestamp=now,
                )
            )
            logger.info(f"Seeding sample document: {filename}")
            rag_pipeline.ingest_document(dest, document_id, filename)


def reprocess_failed_documents() -> None:
    """Retry FAILED documents once OCR / extraction improvements are available."""
    try:
        docs = db.get_all_documents()
    except Exception as exc:
        logger.warning(f"Could not list documents for reprocess: {exc}")
        return

    for doc in docs:
        if doc.processing_status != "FAILED":
            continue
        path = Path(doc.file_path)
        if not path.exists():
            logger.warning(f"Failed document file missing, skip reprocess: {doc.original_filename}")
            continue
        logger.info(f"Auto-reprocessing failed document: {doc.original_filename}")
        rag_pipeline.ingest_document(path, doc.document_id, doc.original_filename)
