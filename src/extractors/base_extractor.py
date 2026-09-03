from abc import ABC, abstractmethod
from typing import List, Optional
from src.core.models import ItemDetails, PdfAnalysis

class BaseExtractor(ABC):
    @abstractmethod
    def extract_items(self, raw_text: str) -> List[ItemDetails]:
        """Extract structured items from raw text."""
        pass

    def extract_items_from_text(self, raw_text: str) -> List[ItemDetails]:
        """Alias for extract_items for backwards compatibility."""
        return self.extract_items(raw_text)

    def analyze_pdf_text(self, pdf_text: str) -> Optional[PdfAnalysis]:
        """Performs quantitative risk, valuation, and defect analysis on text extracted from PDF edicts/perito reports."""
        return None

    def analyze_pdf_report(self, pdf_text: str) -> Optional[PdfAnalysis]:
        """Alias for analyze_pdf_text for backwards compatibility."""
        return self.analyze_pdf_text(pdf_text)
