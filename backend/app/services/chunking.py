"""Text chunking service preserving document, page, and sequence metadata."""
import uuid
import re
import json
import logging
from dataclasses import dataclass
from typing import List, Optional
from app.config import settings
from app.services.pdf_processor import ExtractedDocument
from app.database.models import ChunkRecord

logger = logging.getLogger(__name__)


@dataclass
class ChunkItem:
    chunk_id: str
    document_id: str
    original_filename: str
    chunk_text: str
    start_page: int
    end_page: int
    chunk_sequence: int
    character_count: int
    word_count: int

    def to_record(self) -> ChunkRecord:
        """Convert to database entity ChunkRecord."""
        meta = {
            "original_filename": self.original_filename,
            "character_count": self.character_count,
            "word_count": self.word_count
        }
        return ChunkRecord(
            chunk_id=self.chunk_id,
            document_id=self.document_id,
            chunk_text=self.chunk_text,
            start_page=self.start_page,
            end_page=self.end_page,
            chunk_sequence=self.chunk_sequence,
            metadata_json=json.dumps(meta)
        )


class ChunkingService:
    """Splits extracted document pages into coherent overlapping text chunks."""

    def __init__(self, chunk_size: Optional[int] = None, chunk_overlap: Optional[int] = None):
        self.chunk_size = chunk_size or settings.CHUNK_SIZE
        self.chunk_overlap = chunk_overlap or settings.CHUNK_OVERLAP

        if self.chunk_overlap >= self.chunk_size:
            raise ValueError("chunk_overlap must be strictly less than chunk_size")

    def _split_into_units(self, text: str) -> List[str]:
        """Split text by paragraphs or sentence boundaries."""
        # Split on double newline first (paragraphs)
        paragraphs = [p.strip() for p in text.split("\n\n") if p.strip()]
        units = []
        for para in paragraphs:
            if len(para) <= self.chunk_size:
                units.append(para)
            else:
                # Split large paragraphs by sentences
                sentences = re.split(r"(?<=[.!?])\s+", para)
                curr = ""
                for sent in sentences:
                    sent = sent.strip()
                    if not sent:
                        continue
                    if len(curr) + len(sent) + 1 <= self.chunk_size:
                        curr = f"{curr} {sent}".strip()
                    else:
                        if curr:
                            units.append(curr)
                        # If a single sentence exceeds chunk_size, split by words
                        if len(sent) > self.chunk_size:
                            words = sent.split()
                            w_curr = ""
                            for w in words:
                                if len(w_curr) + len(w) + 1 <= self.chunk_size:
                                    w_curr = f"{w_curr} {w}".strip()
                                else:
                                    if w_curr:
                                        units.append(w_curr)
                                    w_curr = w
                            if w_curr:
                                units.append(w_curr)
                            curr = ""
                        else:
                            curr = sent
                if curr:
                    units.append(curr)
        return units

    def chunk_document(self, doc: ExtractedDocument) -> List[ChunkItem]:
        """Chunk all pages of an ExtractedDocument while preserving 1-based page metadata."""
        chunks: List[ChunkItem] = []
        sequence = 0

        for page in doc.pages:
            page_text = page.text.strip()
            if not page_text:
                continue

            units = self._split_into_units(page_text)
            if not units:
                continue

            # Sliding window over units for this page
            i = 0
            while i < len(units):
                chunk_units = []
                current_len = 0
                j = i

                while j < len(units):
                    unit_len = len(units[j])
                    if current_len + unit_len + 1 <= self.chunk_size or not chunk_units:
                        chunk_units.append(units[j])
                        current_len += unit_len + 1
                        j += 1
                    else:
                        break

                chunk_text = "\n\n".join(chunk_units).strip()
                if chunk_text:
                    sequence += 1
                    chunks.append(ChunkItem(
                        chunk_id=str(uuid.uuid4()),
                        document_id=doc.document_id,
                        original_filename=doc.original_filename,
                        chunk_text=chunk_text,
                        start_page=page.page_number,
                        end_page=page.page_number,
                        chunk_sequence=sequence,
                        character_count=len(chunk_text),
                        word_count=len(chunk_text.split())
                    ))

                if j >= len(units):
                    break

                # Advance with overlap
                # Backtrack slightly to retain overlap if possible
                overlap_chars = 0
                backtrack_count = 0
                for k in range(len(chunk_units) - 1, -1, -1):
                    overlap_chars += len(chunk_units[k])
                    backtrack_count += 1
                    if overlap_chars >= self.chunk_overlap or backtrack_count >= len(chunk_units):
                        break

                advance = max(1, len(chunk_units) - backtrack_count)
                i += advance

        return chunks


# Global chunking service instance
chunking_service = ChunkingService()
