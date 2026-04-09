"""
Document parsing utilities for resumes.
Supports PDF, DOCX, TXT formats.
"""

import logging
from pathlib import Path
from typing import Optional
from pypdf import PdfReader
from docx import Document

logger = logging.getLogger(__name__)


class DocumentParser:
    """Parse documents (PDF, DOCX, TXT)."""

    SUPPORTED_FORMATS = {".pdf", ".docx", ".txt"}

    @staticmethod
    def parse_file(file_path: str) -> Optional[str]:
        """Parse document and extract text."""
        path = Path(file_path)

        if path.suffix.lower() not in DocumentParser.SUPPORTED_FORMATS:
            logger.warning(f"Unsupported file format: {path.suffix}")
            return None

        try:
            if path.suffix.lower() == ".pdf":
                return DocumentParser._parse_pdf(str(path))
            elif path.suffix.lower() == ".docx":
                return DocumentParser._parse_docx(str(path))
            elif path.suffix.lower() == ".txt":
                return DocumentParser._parse_txt(str(path))
        except Exception as e:
            logger.error(f"Error parsing file {file_path}: {e}")
            return None

    @staticmethod
    def _parse_pdf(file_path: str) -> Optional[str]:
        """Extract text from PDF."""
        text = []
        try:
            with open(file_path, "rb") as file:
                pdf_reader = PdfReader(file)
                for page in pdf_reader.pages:
                    text.append(page.extract_text())
            return "\n".join(text)
        except Exception as e:
            logger.error(f"Error parsing PDF: {e}")
            return None

    @staticmethod
    def _parse_docx(file_path: str) -> Optional[str]:
        """Extract text from DOCX."""
        try:
            doc = Document(file_path)
            paragraphs = [para.text for para in doc.paragraphs]
            return "\n".join(paragraphs)
        except Exception as e:
            logger.error(f"Error parsing DOCX: {e}")
            return None

    @staticmethod
    def _parse_txt(file_path: str) -> Optional[str]:
        """Extract text from TXT."""
        try:
            with open(file_path, "r", encoding="utf-8") as file:
                return file.read()
        except Exception as e:
            logger.error(f"Error parsing TXT: {e}")
            return None

    @staticmethod
    def extract_skills(text: str) -> list:
        """Extract skills from resume text (stub for AI-powered extraction)."""
        # This is a stub - in production, use NLP or LLM-based extraction
        common_skills = [
            "python", "javascript", "typescript", "java", "c++", "go", "rust",
            "react", "vue", "angular", "fastapi", "django", "flask",
            "postgresql", "mongodb", "redis", "elasticsearch",
            "aws", "gcp", "azure", "docker", "kubernetes",
            "git", "ci/cd", "agile", "sql", "html", "css",
        ]

        text_lower = text.lower()
        found_skills = [skill for skill in common_skills if skill in text_lower]

        return list(set(found_skills))  # Remove duplicates


def extract_skills(text: str) -> list[str]:
    """Module-level helper for compatibility with service imports."""
    return DocumentParser.extract_skills(text)
