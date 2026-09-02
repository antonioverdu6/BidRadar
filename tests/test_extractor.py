from unittest.mock import MagicMock, patch
import pytest
from src.core.models import ItemDetails, LiquidityCategory
from src.processing.gemini_extractor import GeminiExtractor, ItemDetailsList

def test_gemini_extractor_empty_text():
    with patch.dict("os.environ", {"GOOGLE_API_KEY": "fake_key"}):
        with patch("src.processing.gemini_extractor.genai.Client"):
            extractor = GeminiExtractor()
            items = extractor.extract_items("")
            assert items == []

def test_gemini_extractor_mocked_success():
    mock_items = [
        ItemDetails(
            brand="Lenovo",
            model="ThinkPad T480",
            description="Laptop computer in good condition",
            quantity=5,
            condition="Used",
            estimated_market_value=250.0,
            liquidity=LiquidityCategory.HIGH
        )
    ]
    
    with patch.dict("os.environ", {"GOOGLE_API_KEY": "fake_key"}):
        with patch("src.processing.gemini_extractor.genai.Client") as mock_client_cls:
            mock_client_instance = MagicMock()
            mock_client_cls.return_value = mock_client_instance
            
            mock_response = MagicMock()
            mock_response.parsed = ItemDetailsList(items=mock_items)
            mock_client_instance.models.generate_content.return_value = mock_response
            
            extractor = GeminiExtractor()
            items = extractor.extract_items("Lote de 5 portátiles Lenovo ThinkPad T480 usados")
            
            assert len(items) == 1
            assert items[0].brand == "Lenovo"
            assert items[0].quantity == 5
            assert items[0].liquidity == LiquidityCategory.HIGH
