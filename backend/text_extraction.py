"""
Utilities to extract text from PDF and DOCX files.

These operate server-side and do not expose raw files directly to clients.
"""

import io
from typing import Optional

from pdfminer.high_level import extract_text as pdf_extract_text
from pdfminer.pdfparser import PDFSyntaxError
from pdfminer.psparser import PSEOF
from docx import Document

from .file_utils import get_file_path


def extract_text_from_submission(stored_filename: str) -> Optional[str]:
    """
    Extract plain text from a stored submission file.
    Returns None if extraction fails, which can be treated as an error.
    """
    path = get_file_path(stored_filename)
    if stored_filename.lower().endswith(".pdf"):
        try:
            text = pdf_extract_text(path)
            return text or ""
        except (PDFSyntaxError, PSEOF, ValueError):
            return None
    elif stored_filename.lower().endswith(".docx"):
        try:
            doc = Document(path)
            return "\n".join(p.text for p in doc.paragraphs)
        except Exception:
            return None
    else:
        # Should not happen if we validate extensions, but be defensive
        return None

