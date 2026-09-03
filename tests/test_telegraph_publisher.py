import pytest
from unittest.mock import MagicMock, patch
from src.core.models import Auction, ItemDetails, PdfAnalysis, HandlingCategory
from src.alerts.telegraph_publisher import TelegraphPublisher

@pytest.fixture
def mock_auction():
    return Auction(
        auction_id="SUB-JV-2026-264374",
        url="https://subastas.boe.es/test",
        status="Active",
        valuation_amount=300000.0,
        items=[
            ItemDetails(
                category="Vehicles",
                brand="JONGERT",
                model="22D",
                specifications="Eslora 23.2m",
                description="Velero de acero",
                quantity=1,
                condition="Used",
                handling_type=HandlingCategory.BULK_WAREHOUSE,
                estimated_market_value=380000.0,
                market_price_min=250000.0,
                market_price_max=520000.0
            )
        ],
        pdf_analysis=PdfAnalysis(
            document_type="Pliego de Condiciones",
            asset_condition_score="GOOD",
            operational_status="Requires Repairs",
            identified_defects_and_liabilities=["Falta vela de mesana"],
            key_risk_factors=["Cargas desconocidas"],
            quantitative_metrics=[]
        )
    )

def test_telegraph_publisher_create_page(mock_auction):
    mock_token = "fake_telegraph_token"
    with patch.object(TelegraphPublisher, "get_access_token", return_value=mock_token):
        with patch("httpx.Client.post") as mock_post:
            mock_post.return_value.status_code = 200
            mock_post.return_value.json.return_value = {
                "result": {"url": "https://telegra.ph/Ficha-Subasta-TEST-123"}
            }
            url = TelegraphPublisher.create_auction_page(mock_auction)
            assert url == "https://telegra.ph/Ficha-Subasta-TEST-123"
