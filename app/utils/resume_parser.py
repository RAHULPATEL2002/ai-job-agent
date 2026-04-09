"""
Resume upload parsing utilities (PDF/DOCX).
"""

from __future__ import annotations

import logging
from io import BytesIO
from pathlib import Path

from docx import Document
from pypdf import PdfReader

logger = logging.getLogger(__name__)

SUPPORTED_EXTENSIONS = {"pdf", "docx"}


def extract_text_from_file(file_name: str, file_bytes: bytes) -> str:
    """
    Extract text from uploaded resume bytes.
    Supports PDF and DOCX only.
    """
    extension = Path(file_name).suffix.lower().lstrip(".")
    if extension not in SUPPORTED_EXTENSIONS:
        raise ValueError("Unsupported file format. Only PDF and DOCX are allowed.")

    if extension == "pdf":
        return _extract_pdf_text(file_bytes)
    return _extract_docx_text(file_bytes)


def _extract_pdf_text(file_bytes: bytes) -> str:
    buffer = BytesIO(file_bytes)
    reader = PdfReader(buffer)
    chunks: list[str] = []
    for page in reader.pages:
        page_text = page.extract_text() or ""
        if page_text.strip():
            chunks.append(page_text)
    return _normalize_text("\n".join(chunks))


def _extract_docx_text(file_bytes: bytes) -> str:
    buffer = BytesIO(file_bytes)
    document = Document(buffer)
    paragraphs = [paragraph.text for paragraph in document.paragraphs if paragraph.text.strip()]
    return _normalize_text("\n".join(paragraphs))


def _normalize_text(value: str) -> str:
    return " ".join(value.split()).strip()
