from abc import ABC, abstractmethod
from typing import List
from src.core.models import ItemDetails

class BaseExtractor(ABC):
    @abstractmethod
    def extract_items(self, raw_text: str) -> List[ItemDetails]:
        """Extract structured items from raw text."""
        pass
