"""PDF text extraction and page processing service using PyMuPDF and OCR fallback."""
import io
import re
import logging
from dataclasses import dataclass, field
from pathlib import Path
from typing import List, Optional
from PIL import Image
import pymupdf  # PyMuPDF
from app.services.ocr_service import ocr_service

logger = logging.getLogger(__name__)


@dataclass
class ExtractedPage:
    page_number: int  # 1-based index
    text: str
    method: str  # "digital", "ocr", "empty", "error", "low_quality"
    character_count: int
    word_count: int
    error_message: Optional[str] = None


@dataclass
class ExtractedDocument:
    document_id: str
    original_filename: str
    pages: List[ExtractedPage]
    total_pages: int
    readable_pages: int
    primary_method: str  # "digital", "ocr", "hybrid", "none"
    warnings: List[str] = field(default_factory=list)


def normalize_text(raw_text: str) -> str:
    """Clean whitespace while preserving paragraph breaks and headings."""
    if not raw_text:
        return ""

    # Replace null bytes and strange control characters
    text = raw_text.replace("\x00", " ").replace("\r\n", "\n").replace("\r", "\n")

    # Replace fancy quotes and dashes
    text = text.replace("“", '"').replace("”", '"').replace("‘", "'").replace("’", "'")
    text = text.replace("—", "-").replace("–", "-")

    # Clean horizontal whitespace per line
    lines = [re.sub(r"[ \t]+", " ", line).strip() for line in text.split("\n")]

    # Collapse consecutive blank lines down to max 2 newlines
    cleaned_lines = []
    blank_count = 0
    for line in lines:
        if not line:
            blank_count += 1
            if blank_count <= 1:
                cleaned_lines.append("")
        else:
            blank_count = 0
            cleaned_lines.append(line)

    return "\n".join(cleaned_lines).strip()


class PDFProcessor:
    """Extracts text page-by-page from PDFs with OCR fallback and page rendering."""

    def is_text_usable(self, text: str, min_words: int = 8, min_alnum: int = 25) -> bool:
        """Evaluate if extracted text has sufficient readable content."""
        if not text:
            return False
        words = text.split()
        alphanumeric = sum(c.isalnum() for c in text)
        return len(words) >= min_words and alphanumeric >= min_alnum

    def is_text_partially_usable(self, text: str) -> bool:
        """Accept sparse but real text so chunking can still index partial pages."""
        if not text:
            return False
        words = text.split()
        alphanumeric = sum(c.isalnum() for c in text)
        return len(words) >= 3 and alphanumeric >= 15

    def _extract_digital_text(self, page: pymupdf.Page) -> str:
        """Try multiple PyMuPDF extraction strategies for digital text layers."""
        candidates = []
        for mode in ("text", "blocks", "dict"):
            try:
                if mode == "text":
                    raw = page.get_text("text") or ""
                elif mode == "blocks":
                    blocks = page.get_text("blocks") or []
                    raw = "\n".join(
                        b[4] for b in blocks
                        if isinstance(b, (list, tuple)) and len(b) > 4 and isinstance(b[4], str)
                    )
                else:
                    data = page.get_text("dict") or {}
                    parts = []
                    for block in data.get("blocks", []):
                        for line in block.get("lines", []):
                            line_text = "".join(
                                span.get("text", "") for span in line.get("spans", [])
                            )
                            if line_text.strip():
                                parts.append(line_text)
                    raw = "\n".join(parts)
                cleaned = normalize_text(raw)
                if cleaned:
                    candidates.append(cleaned)
            except Exception as exc:
                logger.debug(f"Digital extraction mode '{mode}' failed: {exc}")

        if not candidates:
            return ""
        # Prefer the longest non-empty extraction
        return max(candidates, key=len)

    def process_pdf(self, pdf_path: Path, document_id: str, original_filename: str) -> ExtractedDocument:
        """Process a PDF file page by page, preserving 1-based page numbers."""
        if not pdf_path.exists():
            raise FileNotFoundError(f"PDF file not found at: {pdf_path}")

        try:
            doc = pymupdf.open(str(pdf_path))
        except Exception as e:
            raise ValueError(f"Failed to open PDF (corrupted or unsupported format): {str(e)}")

        if doc.is_encrypted:
            # Attempt blank password
            if not doc.authenticate(""):
                doc.close()
                raise ValueError("PDF is password-protected and cannot be processed.")

        total_pages = len(doc)
        if total_pages == 0:
            doc.close()
            raise ValueError("The uploaded PDF has 0 pages.")

        extracted_pages: List[ExtractedPage] = []
        methods_used = set()
        warnings: List[str] = []
        ocr_unavailable_noted = False

        try:
            for page_idx in range(total_pages):
                page_num = page_idx + 1  # 1-based page indexing
                page = doc[page_idx]

                # Step 1: Attempt digital extraction
                digital_clean = self._extract_digital_text(page)

                if self.is_text_usable(digital_clean):
                    words = len(digital_clean.split())
                    chars = len(digital_clean)
                    extracted_pages.append(ExtractedPage(
                        page_number=page_num,
                        text=digital_clean,
                        method="digital",
                        character_count=chars,
                        word_count=words
                    ))
                    methods_used.add("digital")
                    continue

                # Step 2: Fall back to OCR for scanned or low-text pages
                logger.info(f"Page {page_num} in '{original_filename}' has low selectable text. Attempting OCR...")
                try:
                    # 150 DPI balances OCR quality and speed for multi-page scans
                    pix = page.get_pixmap(dpi=150)
                    img_bytes = pix.tobytes("png")
                    pil_img = Image.open(io.BytesIO(img_bytes))
                    ocr_text, ocr_ok, ocr_err = ocr_service.run_ocr(pil_img)
                    ocr_clean = normalize_text(ocr_text)
                except Exception as ocr_exc:
                    ocr_ok = False
                    ocr_clean = ""
                    ocr_err = f"OCR render failed: {ocr_exc}"

                if ocr_ok and self.is_text_usable(ocr_clean, min_words=5, min_alnum=20):
                    words = len(ocr_clean.split())
                    chars = len(ocr_clean)
                    extracted_pages.append(ExtractedPage(
                        page_number=page_num,
                        text=ocr_clean,
                        method="ocr",
                        character_count=chars,
                        word_count=words
                    ))
                    methods_used.add("ocr")
                elif self.is_text_partially_usable(digital_clean):
                    # Keep sparse digital text rather than discarding the page entirely
                    extracted_pages.append(ExtractedPage(
                        page_number=page_num,
                        text=digital_clean,
                        method="low_quality",
                        character_count=len(digital_clean),
                        word_count=len(digital_clean.split()),
                        error_message=ocr_err
                    ))
                    methods_used.add("digital")
                    warnings.append(f"Page {page_num}: using sparse digital text; OCR unavailable or weak.")
                else:
                    err_msg = ocr_err or "Page contains no usable text or scanned content."
                    if "Tesseract OCR" in err_msg and not ocr_unavailable_noted:
                        ocr_unavailable_noted = True
                        warnings.append(err_msg)
                    extracted_pages.append(ExtractedPage(
                        page_number=page_num,
                        text="",
                        method="empty",
                        character_count=0,
                        word_count=0,
                        error_message=err_msg
                    ))
                    warnings.append(f"Page {page_num}: {err_msg}")
        finally:
            doc.close()

        # Determine primary method
        readable_count = sum(
            1 for p in extracted_pages if p.method in ("digital", "ocr", "low_quality") and p.text.strip()
        )
        if "digital" in methods_used and "ocr" in methods_used:
            primary_method = "hybrid"
        elif "digital" in methods_used:
            primary_method = "digital"
        elif "ocr" in methods_used:
            primary_method = "ocr"
        else:
            primary_method = "none"

        return ExtractedDocument(
            document_id=document_id,
            original_filename=original_filename,
            pages=extracted_pages,
            total_pages=total_pages,
            readable_pages=readable_count,
            primary_method=primary_method,
            warnings=warnings
        )

    def render_page_image(self, pdf_path: Path, page_number: int, dpi: int = 150) -> bytes:
        """Render a specific 1-based page of a PDF as PNG bytes for frontend display."""
        if not pdf_path.exists():
            raise FileNotFoundError(f"PDF file not found: {pdf_path}")

        doc = pymupdf.open(str(pdf_path))
        try:
            if page_number < 1 or page_number > len(doc):
                raise IndexError(f"Page number {page_number} is out of bounds (1 to {len(doc)}).")

            page = doc[page_number - 1]
            pix = page.get_pixmap(dpi=dpi)
            return pix.tobytes("png")
        finally:
            doc.close()


# Global PDF Processor instance
pdf_processor = PDFProcessor()
