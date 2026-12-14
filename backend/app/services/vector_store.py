"""FAISS Vector Store with persistence, SQLite synchronization, and index rebuild support."""
import logging
import threading
from pathlib import Path
from typing import List, Optional, Tuple

import numpy as np

try:
    import faiss
except Exception as exc:
    logging.warning("FAISS import failed (%s); using fallback NumPy index.", exc)
    faiss = None


class _FallbackIndexFlatIP:
    """Small NumPy inner-product index compatible with the FAISS API used here."""

    def __init__(self, dimension: int):
        self.dimension = dimension
        self.vectors = np.empty((0, dimension), dtype=np.float32)
        self.ntotal = 0

    def add(self, embeddings: np.ndarray) -> None:
        if embeddings.ndim != 2 or embeddings.shape[1] != self.dimension:
            raise ValueError("Embeddings must be a 2-D array with the correct dimension.")
        embeddings = embeddings.astype(np.float32)
        self.vectors = np.vstack([self.vectors, embeddings])
        self.ntotal = self.vectors.shape[0]

    def search(self, query: np.ndarray, k: int):
        if query.ndim == 1:
            query = query.reshape(1, -1)
        if self.ntotal == 0:
            return (
                np.zeros((1, k), dtype=np.float32),
                np.full((1, k), -1, dtype=np.int64),
            )
        scores = np.dot(query, self.vectors.T)
        top_k = min(k, self.ntotal)
        indices = np.argpartition(-scores[0], top_k - 1)[:top_k]
        top_scores = scores[0, indices]
        order = np.argsort(-top_scores)
        indices = indices[order]
        top_scores = top_scores[order]
        if top_k < k:
            padding = k - top_k
            top_scores = np.concatenate([top_scores, np.zeros(padding, dtype=np.float32)])
            indices = np.concatenate([indices, np.full(padding, -1, dtype=np.int64)])
        return top_scores.reshape(1, -1), indices.reshape(1, -1)


if faiss is not None:
    IndexFlatIP = faiss.IndexFlatIP

    def read_index(path: str):
        return faiss.read_index(path)

    def write_index(index, path: str) -> None:
        faiss.write_index(index, path)
else:
    IndexFlatIP = _FallbackIndexFlatIP

    def read_index(path: str):
        with open(path, "rb") as handle:
            return np.load(handle, allow_pickle=False).item()

    def write_index(index, path: str) -> None:
        np.savez(path, vectors=index.vectors)
        index_file = Path(str(path))
        if index_file.suffix == ".npz":
            return
        npy_path = Path(str(path) + ".npz")
        if npy_path.exists():
            npy_path.replace(index_file)


from app.config import settings
from app.database.sqlite_db import db, DatabaseManager
from app.database.models import ChunkRecord, VectorMappingRecord
from app.services.embedding_service import embedding_service

logger = logging.getLogger(__name__)


class VectorStore:
    """FAISS-based vector search with SQLite mapping synchronization and zero-stale deletion."""

    def __init__(self, index_dir: Optional[Path] = None, database: Optional[DatabaseManager] = None):
        self.index_dir = index_dir or settings.abs_faiss_index_dir
        self.index_file = self.index_dir / "index.faiss"
        self.dimension = settings.EMBEDDING_DIMENSION
        self.lock = threading.Lock()
        self.db = database or db
        self.index = self._load_or_create_index()

    def _load_or_create_index(self):
        if faiss is not None and self.index_file.exists():
            try:
                index = read_index(str(self.index_file))
                logger.info("Loaded existing FAISS index with %s vectors", index.ntotal)
                return index
            except Exception as exc:
                logger.warning("Corrupted or invalid FAISS index file detected (%s). Creating fresh index.", exc)
        return IndexFlatIP(self.dimension)

    def save_index(self) -> None:
        tmp_path = self.index_dir / "index.faiss.tmp"
        try:
            write_index(self.index, str(tmp_path))
            if self.index_file.exists():
                self.index_file.unlink()
            tmp_path.rename(self.index_file)
            logger.info("Successfully saved vector index with %s vectors", self.index.ntotal)
        except Exception as exc:
            if tmp_path.exists():
                tmp_path.unlink()
            logger.error("Failed to persist vector index: %s", exc)
            raise

    def add_document_vectors(
        self,
        document_id: str,
        chunks: List[ChunkRecord],
        embeddings: np.ndarray,
    ) -> None:
        if not chunks:
            return
        if len(chunks) != embeddings.shape[0]:
            raise ValueError(
                f"Mismatch between chunk count ({len(chunks)}) and embedding rows ({embeddings.shape[0]})."
            )

        with self.lock:
            start_vector_id = self.index.ntotal
            self.index.add(embeddings)
            mappings = [
                VectorMappingRecord(
                    vector_id=start_vector_id + i,
                    chunk_id=chunk.chunk_id,
                    document_id=document_id,
                    is_active=1,
                )
                for i, chunk in enumerate(chunks)
            ]
            self.db.insert_vector_mappings(mappings)
            self.save_index()

    def search(
        self,
        query_vector: np.ndarray,
        top_k: Optional[int] = None,
        similarity_threshold: Optional[float] = None,
    ) -> List[Tuple[str, float]]:
        top_k = top_k or settings.RETRIEVAL_TOP_K
        threshold = (
            similarity_threshold
            if similarity_threshold is not None
            else settings.SIMILARITY_THRESHOLD
        )

        with self.lock:
            if self.index.ntotal == 0:
                return []
            search_k = min(self.index.ntotal, max(top_k * 4, 15))
            scores, indices = self.index.search(query_vector, search_k)
            results: List[Tuple[str, float]] = []
            seen_chunks = set()

            for score, vec_id in zip(scores[0], indices[0]):
                if vec_id < 0 or score < threshold:
                    continue
                mapping = self.db.get_active_vector_mapping(int(vec_id))
                if not mapping:
                    continue
                chunk_id, _ = mapping
                if chunk_id in seen_chunks:
                    continue
                seen_chunks.add(chunk_id)
                results.append((chunk_id, float(score)))
                if len(results) >= top_k:
                    break
            return results

    def rebuild_index_from_sqlite(self) -> None:
        with self.lock:
            all_docs = self.db.get_all_documents()
            active_docs = [doc for doc in all_docs if doc.processing_status == "INDEXED"]
            all_chunks: List[ChunkRecord] = []
            for doc in active_docs:
                all_chunks.extend(self.db.get_chunks_for_document(doc.document_id))

            self.index = IndexFlatIP(self.dimension)
            if not all_chunks:
                self.save_index()
                return

            embeddings = embedding_service.embed_texts([chunk.chunk_text for chunk in all_chunks])
            self.index.add(embeddings)
            mappings = [
                VectorMappingRecord(
                    vector_id=vec_id,
                    chunk_id=chunk.chunk_id,
                    document_id=chunk.document_id,
                    is_active=1,
                )
                for vec_id, chunk in enumerate(all_chunks)
            ]
            with self.db.get_connection() as conn:
                conn.execute("DELETE FROM vector_mappings;")
            self.db.insert_vector_mappings(mappings)
            self.save_index()

    def delete_document_vectors(self, document_id: str) -> None:
        self.db.deactivate_vectors_for_document(document_id)
        self.rebuild_index_from_sqlite()


vector_store = VectorStore()
