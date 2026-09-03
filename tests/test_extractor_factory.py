import pytest
from unittest.mock import MagicMock, patch
from src.extractors.base_extractor import BaseExtractor
from src.extractors.heuristic import HeuristicExtractor
from src.extractors.groq import GroqExtractor
from src.extractors.local_ollama import OllamaExtractor
from src.extractors.factory import ExtractorFactory, FallbackChainExtractor
from src.core.models import ItemDetails, LiquidityCategory, HandlingCategory, PdfAnalysis

def test_heuristic_extractor_electronics():
    extractor = HeuristicExtractor()
    text = "Lote de 5 ordenadores portátiles HP ThinkPad en buen estado con pantallas."
    items = extractor.extract_items(text)
    
    assert len(items) >= 1
    assert items[0].quantity == 5
    assert items[0].category == "Electronics"
    assert items[0].brand == "Hp"
    assert items[0].condition == "Used"
    assert items[0].liquidity == LiquidityCategory.HIGH
    assert items[0].handling_type == HandlingCategory.MANAGEABLE

def test_heuristic_extractor_multi_item_splitting():
    extractor = HeuristicExtractor()
    text = "1.- Lote de 10 portátiles Dell ThinkPad;\n2.- Furgoneta SEAT Ibiza año 2020;\n3.- Torno industrial Bosch averiado."
    items = extractor.extract_items(text)

    assert len(items) == 3
    assert items[0].category == "Electronics"
    assert items[0].brand == "Dell"
    assert items[1].category == "Vehicles"
    assert items[1].brand == "Seat"
    assert items[2].category in ["Machinery", "Tools"]
    assert items[2].brand == "Bosch"

def test_heuristic_extractor_pdf_analysis():
    extractor = HeuristicExtractor()
    pdf_text = "Informe de tasación pericial judicial. El bien ha sido valorado en 4.500,00 € por el perito. El motor se encuentra averiado."
    analysis = extractor.analyze_pdf_text(pdf_text)

    assert analysis is not None
    assert analysis.appraiser_valuation_amount == 4500.0
    assert analysis.asset_condition_score == "DEFECTIVE"
    assert analysis.operational_status == "Requires Repairs"

def test_extractor_factory_creation():
    heuristic_ext = ExtractorFactory.get_extractor("heuristic")
    assert isinstance(heuristic_ext, HeuristicExtractor)

    chain_ext = ExtractorFactory.get_extractor("chain")
    assert isinstance(chain_ext, FallbackChainExtractor)

def test_groq_extractor_mocked_http():
    extractor = GroqExtractor(api_key="gsk_mocked_key")
    
    mock_response = MagicMock()
    mock_response.raise_for_status.return_value = None
    mock_response.json.return_value = {
        "choices": [
            {
                "message": {
                    "content": '{"items": [{"description": "MacBook Pro 16", "quantity": 2, "category": "Electronics", "brand": "Apple"}]}'
                }
            }
        ]
    }

    with patch("httpx.Client.post", return_value=mock_response):
        items = extractor.extract_items("Lote de 2 MacBook Pro 16")
        assert len(items) == 1
        assert items[0].description == "MacBook Pro 16"
        assert items[0].quantity == 2
        assert items[0].brand == "Apple"

def test_fallback_chain_groq_primary_success():
    mock_groq = MagicMock(spec=BaseExtractor)
    mock_groq.extract_items.return_value = [
        ItemDetails(description="Groq Extracted Item", quantity=1)
    ]
    mock_heuristic = MagicMock(spec=BaseExtractor)

    chain = FallbackChainExtractor([mock_groq, mock_heuristic])
    results = chain.extract_items("Some auction text")

    assert len(results) == 1
    assert results[0].description == "Groq Extracted Item"
    mock_groq.extract_items.assert_called_once()
    mock_heuristic.extract_items.assert_not_called()

def test_fallback_chain_fallback_to_heuristic():
    mock_primary = MagicMock(spec=BaseExtractor)
    mock_primary.extract_items.side_effect = Exception("Cloud API rate limit")

    mock_heuristic = HeuristicExtractor()

    chain = FallbackChainExtractor([mock_primary, mock_heuristic])
    results = chain.extract_items("Lote de 5 portátiles Lenovo ThinkPad")

    assert len(results) >= 1
    assert results[0].brand == "Lenovo"
    mock_primary.extract_items.assert_called_once()
