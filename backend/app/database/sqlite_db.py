"""SQLite database access layer for University Policy Assistant.
Ensures thread safety, parameterized queries, WAL mode, and foreign keys.
"""
import sqlite3
import json
import logging
from datetime import datetime, timezone
from pathlib import Path
from typing import List, Optional, Tuple, Dict, Any
from app.config import settings
from app.database.models import DocumentRecord, ChunkRecord, VectorMappingRecord

logger = logging.getLogger(__name__)


class DatabaseManager:
    """Manages SQLite connections and queries for document, chunk, and vector metadata."""

    def __init__(self, db_path: Optional[Path] = None):
        self.db_path = db_path or settings.abs_database_path
        self.init_db()

    def get_connection(self) -> sqlite3.Connection:
        """Create a new SQLite connection configured with WAL and foreign keys."""
        conn = sqlite3.connect(str(self.db_path), timeout=30.0)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON;")
        conn.execute("PRAGMA journal_mode = WAL;")
        conn.execute("PRAGMA synchronous = NORMAL;")
        return conn

    def init_db(self) -> None:
        """Initialize database tables and indexes."""
        with self.get_connection() as conn:
            # 1. Documents Table
            conn.execute("""
                CREATE TABLE IF NOT EXISTS documents (
                    document_id TEXT PRIMARY KEY,
                    original_filename TEXT NOT NULL,
                    stored_filename TEXT NOT NULL,
                    content_hash TEXT NOT NULL,
                    file_path TEXT NOT NULL,
                    file_size_bytes INTEGER NOT NULL DEFAULT 0,
                    upload_timestamp TEXT NOT NULL,
                    processing_status TEXT NOT NULL,
                    page_count INTEGER NOT NULL DEFAULT 0,
                    chunk_count INTEGER NOT NULL DEFAULT 0,
                    extraction_method TEXT,
                    error_message TEXT,
                    indexing_config TEXT,
                    updated_timestamp TEXT NOT NULL
                );
            """)

            # 2. Chunks Table
            conn.execute("""
                CREATE TABLE IF NOT EXISTS chunks (
                    chunk_id TEXT PRIMARY KEY,
                    document_id TEXT NOT NULL,
                    chunk_text TEXT NOT NULL,
                    start_page INTEGER NOT NULL,
                    end_page INTEGER NOT NULL,
                    chunk_sequence INTEGER NOT NULL,
                    metadata_json TEXT,
                    created_at TEXT NOT NULL,
                    FOREIGN KEY (document_id) REFERENCES documents (document_id) ON DELETE CASCADE
                );
            """)

            # 3. Vector Mappings Table
            conn.execute("""
                CREATE TABLE IF NOT EXISTS vector_mappings (
                    vector_id INTEGER PRIMARY KEY,
                    chunk_id TEXT NOT NULL,
                    document_id TEXT NOT NULL,
                    is_active INTEGER NOT NULL DEFAULT 1,
                    FOREIGN KEY (chunk_id) REFERENCES chunks (chunk_id) ON DELETE CASCADE,
                    FOREIGN KEY (document_id) REFERENCES documents (document_id) ON DELETE CASCADE
                );
            """)

            # Indexes for high performance
            conn.execute("CREATE INDEX IF NOT EXISTS idx_chunks_document_id ON chunks (document_id);")
            conn.execute("CREATE INDEX IF NOT EXISTS idx_chunks_pages ON chunks (document_id, start_page);")
            conn.execute("CREATE INDEX IF NOT EXISTS idx_vector_chunk_id ON vector_mappings (chunk_id);")
            conn.execute("CREATE INDEX IF NOT EXISTS idx_vector_doc_active ON vector_mappings (document_id, is_active);")
            conn.execute("CREATE INDEX IF NOT EXISTS idx_docs_content_hash ON documents (content_hash);")

    # -------------------------------------------------------------
    # Document Operations
    # -------------------------------------------------------------

    def create_document(self, doc: DocumentRecord) -> DocumentRecord:
        """Register a new document in SQLite using parameterized query."""
        now_str = datetime.now(timezone.utc).isoformat()
        with self.get_connection() as conn:
            conn.execute("""
                INSERT INTO documents (
                    document_id, original_filename, stored_filename, content_hash,
                    file_path, file_size_bytes, upload_timestamp, processing_status,
                    page_count, chunk_count, extraction_method, error_message,
                    indexing_config, updated_timestamp
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?);
            """, (
                doc.document_id, doc.original_filename, doc.stored_filename, doc.content_hash,
                doc.file_path, doc.file_size_bytes, doc.upload_timestamp or now_str,
                doc.processing_status, doc.page_count, doc.chunk_count,
                doc.extraction_method, doc.error_message, doc.indexing_config,
                doc.updated_timestamp or now_str
            ))
        return doc

    def get_document(self, document_id: str) -> Optional[DocumentRecord]:
        """Fetch a single document by its UUID."""
        with self.get_connection() as conn:
            cur = conn.execute("SELECT * FROM documents WHERE document_id = ?;", (document_id,))
            row = cur.fetchone()
            if not row:
                return None
            return DocumentRecord(
                document_id=row["document_id"],
                original_filename=row["original_filename"],
                stored_filename=row["stored_filename"],
                content_hash=row["content_hash"],
                file_path=row["file_path"],
                file_size_bytes=row["file_size_bytes"],
                upload_timestamp=row["upload_timestamp"],
                processing_status=row["processing_status"],
                page_count=row["page_count"],
                chunk_count=row["chunk_count"],
                extraction_method=row["extraction_method"],
                error_message=row["error_message"],
                indexing_config=row["indexing_config"],
                updated_timestamp=row["updated_timestamp"]
            )

    def get_document_by_content_hash(self, content_hash: str) -> Optional[DocumentRecord]:
        """Check if a file with identical content hash has already been registered."""
        with self.get_connection() as conn:
            cur = conn.execute("SELECT * FROM documents WHERE content_hash = ?;", (content_hash,))
            row = cur.fetchone()
            if not row:
                return None
            return DocumentRecord(
                document_id=row["document_id"],
                original_filename=row["original_filename"],
                stored_filename=row["stored_filename"],
                content_hash=row["content_hash"],
                file_path=row["file_path"],
                file_size_bytes=row["file_size_bytes"],
                upload_timestamp=row["upload_timestamp"],
                processing_status=row["processing_status"],
                page_count=row["page_count"],
                chunk_count=row["chunk_count"],
                extraction_method=row["extraction_method"],
                error_message=row["error_message"],
                indexing_config=row["indexing_config"],
                updated_timestamp=row["updated_timestamp"]
            )

    def get_all_documents(self) -> List[DocumentRecord]:
        """Fetch all registered documents ordered by upload timestamp descending."""
        with self.get_connection() as conn:
            cur = conn.execute("SELECT * FROM documents ORDER BY upload_timestamp DESC;")
            records = []
            for row in cur.fetchall():
                records.append(DocumentRecord(
                    document_id=row["document_id"],
                    original_filename=row["original_filename"],
                    stored_filename=row["stored_filename"],
                    content_hash=row["content_hash"],
                    file_path=row["file_path"],
                    file_size_bytes=row["file_size_bytes"],
                    upload_timestamp=row["upload_timestamp"],
                    processing_status=row["processing_status"],
                    page_count=row["page_count"],
                    chunk_count=row["chunk_count"],
                    extraction_method=row["extraction_method"],
                    error_message=row["error_message"],
                    indexing_config=row["indexing_config"],
                    updated_timestamp=row["updated_timestamp"]
                ))
            return records

    def update_document_status(
        self,
        document_id: str,
        status: str,
        page_count: Optional[int] = None,
        chunk_count: Optional[int] = None,
        extraction_method: Optional[str] = None,
        error_message: Optional[str] = None,
        indexing_config: Optional[str] = None
    ) -> bool:
        """Update processing status and extraction statistics for a document."""
        now_str = datetime.now(timezone.utc).isoformat()
        with self.get_connection() as conn:
            cur = conn.execute("SELECT * FROM documents WHERE document_id = ?;", (document_id,))
            current = cur.fetchone()
            if not current:
                return False

            new_page_count = page_count if page_count is not None else current["page_count"]
            new_chunk_count = chunk_count if chunk_count is not None else current["chunk_count"]
            new_extraction = extraction_method if extraction_method is not None else current["extraction_method"]
            new_error = error_message if error_message is not None else current["error_message"]
            new_config = indexing_config if indexing_config is not None else current["indexing_config"]

            conn.execute("""
                UPDATE documents SET
                    processing_status = ?,
                    page_count = ?,
                    chunk_count = ?,
                    extraction_method = ?,
                    error_message = ?,
                    indexing_config = ?,
                    updated_timestamp = ?
                WHERE document_id = ?;
            """, (
                status, new_page_count, new_chunk_count, new_extraction,
                new_error, new_config, now_str, document_id
            ))
            return True

    def delete_document(self, document_id: str) -> bool:
        """Completely remove a document, its chunks, and vector mappings in a transaction."""
        with self.get_connection() as conn:
            conn.execute("DELETE FROM vector_mappings WHERE document_id = ?;", (document_id,))
            conn.execute("DELETE FROM chunks WHERE document_id = ?;", (document_id,))
            cur = conn.execute("DELETE FROM documents WHERE document_id = ?;", (document_id,))
            return cur.rowcount > 0

    # -------------------------------------------------------------
    # Chunk Operations
    # -------------------------------------------------------------

    def insert_chunks(self, chunks: List[ChunkRecord]) -> int:
        """Batch insert chunks in a single transaction."""
        if not chunks:
            return 0
        now_str = datetime.now(timezone.utc).isoformat()
        with self.get_connection() as conn:
            data = [
                (
                    c.chunk_id, c.document_id, c.chunk_text, c.start_page,
                    c.end_page, c.chunk_sequence, c.metadata_json,
                    c.created_at or now_str
                )
                for c in chunks
            ]
            conn.executemany("""
                INSERT INTO chunks (
                    chunk_id, document_id, chunk_text, start_page,
                    end_page, chunk_sequence, metadata_json, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?);
            """, data)
        return len(chunks)

    def clear_chunks_for_document(self, document_id: str) -> None:
        """Clear existing chunks and vector mappings for a document before reprocessing."""
        with self.get_connection() as conn:
            conn.execute("DELETE FROM vector_mappings WHERE document_id = ?;", (document_id,))
            conn.execute("DELETE FROM chunks WHERE document_id = ?;", (document_id,))

    def get_chunks_for_document(self, document_id: str) -> List[ChunkRecord]:
        """Fetch all chunks for a document ordered by sequence."""
        with self.get_connection() as conn:
            cur = conn.execute(
                "SELECT * FROM chunks WHERE document_id = ? ORDER BY chunk_sequence ASC;",
                (document_id,)
            )
            return [
                ChunkRecord(
                    chunk_id=row["chunk_id"],
                    document_id=row["document_id"],
                    chunk_text=row["chunk_text"],
                    start_page=row["start_page"],
                    end_page=row["end_page"],
                    chunk_sequence=row["chunk_sequence"],
                    metadata_json=row["metadata_json"],
                    created_at=row["created_at"]
                )
                for row in cur.fetchall()
            ]

    def get_chunk(self, chunk_id: str) -> Optional[ChunkRecord]:
        """Fetch a specific chunk by its ID."""
        with self.get_connection() as conn:
            cur = conn.execute("SELECT * FROM chunks WHERE chunk_id = ?;", (chunk_id,))
            row = cur.fetchone()
            if not row:
                return None
            return ChunkRecord(
                chunk_id=row["chunk_id"],
                document_id=row["document_id"],
                chunk_text=row["chunk_text"],
                start_page=row["start_page"],
                end_page=row["end_page"],
                chunk_sequence=row["chunk_sequence"],
                metadata_json=row["metadata_json"],
                created_at=row["created_at"]
            )

    def get_chunks_by_ids(self, chunk_ids: List[str]) -> List[ChunkRecord]:
        """Fetch multiple chunks by their IDs."""
        if not chunk_ids:
            return []
        placeholders = ",".join("?" for _ in chunk_ids)
        with self.get_connection() as conn:
            cur = conn.execute(
                f"SELECT * FROM chunks WHERE chunk_id IN ({placeholders});",
                chunk_ids
            )
            return [
                ChunkRecord(
                    chunk_id=row["chunk_id"],
                    document_id=row["document_id"],
                    chunk_text=row["chunk_text"],
                    start_page=row["start_page"],
                    end_page=row["end_page"],
                    chunk_sequence=row["chunk_sequence"],
                    metadata_json=row["metadata_json"],
                    created_at=row["created_at"]
                )
                for row in cur.fetchall()
            ]

    # -------------------------------------------------------------
    # Vector Mapping Operations
    # -------------------------------------------------------------

    def insert_vector_mappings(self, mappings: List[VectorMappingRecord]) -> None:
        """Store stable relationships between FAISS vector IDs and chunks."""
        if not mappings:
            return
        with self.get_connection() as conn:
            data = [(m.vector_id, m.chunk_id, m.document_id, m.is_active) for m in mappings]
            conn.executemany("""
                INSERT OR REPLACE INTO vector_mappings (vector_id, chunk_id, document_id, is_active)
                VALUES (?, ?, ?, ?);
            """, data)

    def get_active_vector_mapping(self, vector_id: int) -> Optional[Tuple[str, str]]:
        """Get (chunk_id, document_id) for an active vector ID."""
        with self.get_connection() as conn:
            cur = conn.execute("""
                SELECT vm.chunk_id, vm.document_id
                FROM vector_mappings vm
                JOIN documents d ON vm.document_id = d.document_id
                WHERE vm.vector_id = ? AND vm.is_active = 1 AND d.processing_status = 'INDEXED';
            """, (vector_id,))
            row = cur.fetchone()
            if not row:
                return None
            return (row["chunk_id"], row["document_id"])

    def get_all_active_vector_mappings(self) -> List[VectorMappingRecord]:
        """Fetch all active vector mappings."""
        with self.get_connection() as conn:
            cur = conn.execute("""
                SELECT vm.* FROM vector_mappings vm
                JOIN documents d ON vm.document_id = d.document_id
                WHERE vm.is_active = 1 AND d.processing_status = 'INDEXED'
                ORDER BY vm.vector_id ASC;
            """)
            return [
                VectorMappingRecord(
                    vector_id=row["vector_id"],
                    chunk_id=row["chunk_id"],
                    document_id=row["document_id"],
                    is_active=row["is_active"]
                )
                for row in cur.fetchall()
            ]

    def deactivate_vectors_for_document(self, document_id: str) -> None:
        """Mark vectors for a deleted or modified document as inactive."""
        with self.get_connection() as conn:
            conn.execute("UPDATE vector_mappings SET is_active = 0 WHERE document_id = ?;", (document_id,))


# Global database instance
db = DatabaseManager()
