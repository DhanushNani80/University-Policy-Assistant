"""Unit tests for PDF Processor and page rendering."""
import pytest
from pathlib import Path
from app.services.pdf_processor import PDFProcessor, normalize_text


def test_normalize_text():
    raw = "  Line 1   with    extra  spaces. \r\n\r\n\r\nLine 2 with “fancy quotes” and — dashes. "
    cleaned = normalize_text(raw)
    assert "Line 1 with extra spaces." in cleaned
    assert 'Line 2 with "fancy quotes" and - dashes.' in cleaned
    assert "\r" not in cleaned


def test_process_sample_pdf(sample_pdf_dir):
    pdf_path = sample_pdf_dir / "academic_regulations_2025.pdf"
    assert pdf_path.exists(), "Sample PDF must exist"

    processor = PDFProcessor()
    doc = processor.process_pdf(
        pdf_path=pdf_path,
        document_id="test-doc-1",
        original_filename="academic_regulations_2025.pdf"
    )

    assert doc.document_id == "test-doc-1"
    assert doc.total_pages == 2
    assert doc.readable_pages == 2
    assert len(doc.pages) == 2

    # Check 1-based page numbers
    assert doc.pages[0].page_number == 1
    assert doc.pages[1].page_number == 2

    # Check content
    assert "75%" in doc.pages[0].text
    assert "65%" in doc.pages[0].text
    assert "CGPA" in doc.pages[1].text


def test_render_page_image(sample_pdf_dir):
    pdf_path = sample_pdf_dir / "academic_regulations_2025.pdf"
    processor = PDFProcessor()

    img_bytes = processor.render_page_image(pdf_path, page_number=1)
    assert img_bytes.startswith(b"\x89PNG"), "Rendered output must be a valid PNG image"

    # Out of bounds page should raise IndexError
    with pytest.raises(IndexError):
        processor.render_page_image(pdf_path, page_number=99)
