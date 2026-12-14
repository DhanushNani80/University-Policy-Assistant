"""Embedding generation service using Sentence Transformers and L2 normalization."""
from __future__ import annotations
import logging
from typing import List, Any, TYPE_CHECKING
import numpy as np
from app.config import settings

if TYPE_CHECKING:
    from sentence_transformers import SentenceTransformer

logger = logging.getLogger(__name__)


class EmbeddingService:
    """Manages the SentenceTransformer model and generates normalized dense vectors."""

    def __init__(self, model_name: str = None):
        self.model_name = model_name or settings.EMBEDDING_MODEL_NAME
        self._model = None
        self.dimension = settings.EMBEDDING_DIMENSION

    @property
    def model(self) -> Any:
        """Lazy load the sentence transformer model on first access."""
        if self._model is None:
            logger.info(f"Loading SentenceTransformer model: {self.model_name}")
            try:
                from sentence_transformers import SentenceTransformer
                self._model = SentenceTransformer(self.model_name)
                # Verify dimension
                test_emb = self._model.encode(["test"], convert_to_numpy=True)
                self.dimension = test_emb.shape[1]
                logger.info(f"Embedding model loaded successfully. Dimension: {self.dimension}")
            except Exception as e:
                logger.error(f"Failed to load embedding model '{self.model_name}': {str(e)}")
                raise RuntimeError(f"Embedding model initialization failed: {str(e)}")
        return self._model

    def embed_texts(self, texts: List[str], batch_size: int = None) -> np.ndarray:
        """Generate L2-normalized embeddings for a list of document chunk texts.
        Output shape: (len(texts), dimension), dtype=float32
        """
        if not texts:
            return np.empty((0, self.dimension), dtype=np.float32)

        batch_size = batch_size or settings.EMBEDDING_BATCH_SIZE
        embeddings = self.model.encode(
            texts,
            batch_size=batch_size,
            show_progress_bar=False,
            convert_to_numpy=True,
            normalize_embeddings=True  # L2 normalization for exact Cosine Similarity with FlatIP
        )
        return embeddings.astype(np.float32)

    def embed_query(self, query: str) -> np.ndarray:
        """Generate L2-normalized embedding for a user question.
        Output shape: (1, dimension), dtype=float32
        """
        if not query or not query.strip():
            raise ValueError("Query string cannot be empty.")

        emb = self.model.encode(
            [query.strip()],
            show_progress_bar=False,
            convert_to_numpy=True,
            normalize_embeddings=True
        )
        return emb.astype(np.float32)


# Global embedding service instance
embedding_service = EmbeddingService()
