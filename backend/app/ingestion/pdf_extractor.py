import os
import re
import hashlib
import shutil
import logging
from dataclasses import dataclass
from typing import List, Optional
import pymupdf

logger = logging.getLogger(__name__)

MAX_PDF_SIZE_BYTES = 25 * 1024 * 1024  # 25 MB


class PDFExtractionError(Exception):
    """Raised when a PDF is invalid, corrupted, or yields no extractable text."""
    pass


@dataclass
class PageText:
    page_number: int
    text: str
    used_ocr: bool = False


@dataclass
class ExtractedDocument:
    total_pages: int
    pages: List[PageText]
    full_text: str
    used_ocr: bool


def validate_pdf_bytes(content: bytes, filename: str) -> None:
    """Validate file extension, size, non-emptiness, and PDF magic header."""
    if not filename or not filename.lower().endswith(".pdf"):
        raise PDFExtractionError("Invalid file type. Only PDF (.pdf) files are supported.")
    if not content:
        raise PDFExtractionError("Uploaded PDF file is empty.")
    if len(content) > MAX_PDF_SIZE_BYTES:
        raise PDFExtractionError("Uploaded PDF exceeds the 25 MB size limit.")
    if not content[:1024].lstrip().startswith(b"%PDF-"):
        raise PDFExtractionError("Invalid PDF structure: missing %PDF- header.")


def compute_sha256(content: bytes) -> str:
    return hashlib.sha256(content).hexdigest()


def sanitize_filename(filename: str) -> str:
    base = os.path.basename(filename or "contract.pdf")
    sanitized = re.sub(r"[^A-Za-z0-9._-]", "_", base)
    return sanitized[:200] or "contract.pdf"


def _ocr_page(page: pymupdf.Page) -> str:
    """Attempt OCR fallback on a scanned PDF page using pytesseract if available."""
    try:
        import pytesseract
        from PIL import Image
        import io

        if not shutil.which("tesseract"):
            return ""
        pix = page.get_pixmap(dpi=200)
        img = Image.open(io.BytesIO(pix.tobytes("png")))
        return pytesseract.image_to_string(img) or ""
    except Exception as exc:
        logger.warning("OCR fallback failed on page %s: %s", page.number + 1, exc)
        return ""


def extract_text_from_pdf(file_path: str, enable_ocr_fallback: bool = True) -> ExtractedDocument:
    """
    Extract text page-by-page from a PDF using PyMuPDF, preserving page numbers.
    Falls back to Tesseract OCR if a page has negligible selectable text and Tesseract is installed.
    """
    if not os.path.exists(file_path):
        raise PDFExtractionError("Stored PDF file not found.")

    try:
        doc = pymupdf.open(file_path)
    except Exception as exc:
        raise PDFExtractionError(f"Failed to open PDF (file may be corrupted or encrypted): {exc}") from exc

    try:
        if doc.is_encrypted:
            raise PDFExtractionError("Encrypted/password-protected PDFs are not supported.")

        total_pages = len(doc)
        if total_pages == 0:
            raise PDFExtractionError("PDF contains zero pages.")

        pages: List[PageText] = []
        any_ocr = False

        for idx in range(total_pages):
            page = doc[idx]
            raw_text = page.get_text("text") or ""
            used_ocr = False

            if len(raw_text.strip()) < 20 and enable_ocr_fallback:
                ocr_text = _ocr_page(page)
                if len(ocr_text.strip()) > len(raw_text.strip()):
                    raw_text = ocr_text
                    used_ocr = True
                    any_ocr = True

            pages.append(PageText(
                page_number=idx + 1,
                text=raw_text,
                used_ocr=used_ocr,
            ))

        full_text = "\n\n".join(p.text for p in pages if p.text.strip())
        if len(re.sub(r"\s+", "", full_text)) < 10:
            raise PDFExtractionError(
                "No readable text could be extracted from this PDF. "
                "If this is a scanned document, please ensure Tesseract OCR is installed or upload a text-searchable PDF."
            )

        return ExtractedDocument(
            total_pages=total_pages,
            pages=pages,
            full_text=full_text,
            used_ocr=any_ocr,
        )
    finally:
        doc.close()
