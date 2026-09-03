import io
import logging
from typing import Optional
from pypdf import PdfReader

logger = logging.getLogger(__name__)

class PdfParser:
    @staticmethod
    def extract_text_from_bytes(pdf_bytes: bytes) -> str:
        """Extract plain text from binary PDF data."""
        if not pdf_bytes:
            logger.warning("Empty PDF bytes provided.")
            return ""

        try:
            reader = PdfReader(io.BytesIO(pdf_bytes))
            text_pages = []
            for i, page in enumerate(reader.pages):
                extracted = page.extract_text()
                if extracted:
                    text_pages.append(extracted)
            
            full_text = "\n".join(text_pages).strip()
            logger.info(f"Extracted {len(full_text)} character(s) across {len(reader.pages)} page(s) from PDF.")
            return full_text
        except Exception as e:
            logger.error(f"Failed to extract text from PDF: {e}", exc_info=True)
            return ""

    @classmethod
    def extract_text_from_pdf_bytes(cls, pdf_bytes: bytes) -> str:
        """Alias for extract_text_from_bytes for backwards compatibility."""
        return cls.extract_text_from_bytes(pdf_bytes)
