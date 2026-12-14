"""OCR Service for scanned or unreadable PDF pages using Tesseract."""
import logging
from typing import Tuple, Optional
from PIL import Image, ImageEnhance, ImageFilter, ImageOps
import pytesseract
from app.config import settings

logger = logging.getLogger(__name__)


class OCRService:
    """Manages Tesseract OCR integration with Windows environment detection."""

    def __init__(self):
        self.tesseract_path = settings.resolve_tesseract_path()
        self.is_available = self.tesseract_path is not None
        if self.is_available:
            pytesseract.pytesseract.tesseract_cmd = self.tesseract_path
            logger.info(f"Tesseract OCR initialized at: {self.tesseract_path}")
        else:
            logger.warning(
                "Tesseract OCR executable not detected on system. "
                "Digital text extraction is available, but scanned pages will report missing OCR dependency."
            )

    def refresh_availability(self) -> bool:
        """Re-detect Tesseract (useful after installing OCR mid-session)."""
        self.tesseract_path = settings.resolve_tesseract_path()
        self.is_available = self.tesseract_path is not None
        if self.is_available:
            pytesseract.pytesseract.tesseract_cmd = self.tesseract_path
            logger.info(f"Tesseract OCR refreshed at: {self.tesseract_path}")
        return self.is_available

    def _preprocess(self, pil_image: Image.Image) -> Image.Image:
        """Improve OCR accuracy on scanned policy pages."""
        img = pil_image.convert("L")
        # Upscale small page renders for better character recognition
        if max(img.size) < 1600:
            scale = 1600 / max(img.size)
            new_size = (int(img.width * scale), int(img.height * scale))
            img = img.resize(new_size, Image.Resampling.LANCZOS)
        img = ImageOps.autocontrast(img)
        img = ImageEnhance.Contrast(img).enhance(1.4)
        img = ImageEnhance.Sharpness(img).enhance(1.2)
        img = img.filter(ImageFilter.MedianFilter(size=3))
        return img

    def run_ocr(self, pil_image: Image.Image) -> Tuple[str, bool, Optional[str]]:
        """Run OCR on a PIL image.
        Returns:
            Tuple[extracted_text, success_bool, error_message]
        """
        if not self.is_available:
            # Attempt a late refresh in case Tesseract was installed after startup
            if not self.refresh_availability():
                return (
                    "",
                    False,
                    "Tesseract OCR is required for scanned/image-only PDFs but was not found. "
                    "Install Tesseract OCR and set TESSERACT_CMD in backend/.env, then click Reprocess."
                )

        try:
            prepared = self._preprocess(pil_image)
            # Prefer a single fast PSM; only retry alternate modes if output is weak
            primary = f"--psm 6 --oem 3 -l {settings.TESSERACT_LANG}"
            best_text = (pytesseract.image_to_string(prepared, config=primary) or "").strip()
            if len(best_text.split()) < 20:
                for config in (
                    f"--psm 1 --oem 3 -l {settings.TESSERACT_LANG}",
                    f"--psm 4 --oem 3 -l {settings.TESSERACT_LANG}",
                ):
                    text = (pytesseract.image_to_string(prepared, config=config) or "").strip()
                    if len(text) > len(best_text):
                        best_text = text
                    if len(best_text.split()) >= 40:
                        break

            if not best_text:
                return "", False, "OCR completed but produced no readable text on this page."

            return best_text, True, None
        except Exception as e:
            err_msg = f"OCR execution failed: {str(e)}"
            logger.error(err_msg)
            return "", False, err_msg


# Global singleton OCR service
ocr_service = OCRService()
