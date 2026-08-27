import pytest
from unittest.mock import MagicMock, patch
from src.core.models import Auction, ItemDetails, LiquidityCategory, HandlingCategory, OpportunityTier
from src.processing.market_pricer import MarketPricer, MarketPriceEstimate

def test_market_pricer_fallback_on_error():
    item = ItemDetails(
        category="Electronics",
        brand="TestBrand",
        model="TestModel",
        description="Test description",
        quantity=1,
        handling_type=HandlingCategory.MANAGEABLE
    )
    
    with patch.object(MarketPricer, "__init__", return_value=None):
        pricer = MarketPricer.__new__(MarketPricer)
        pricer.client = MagicMock()
        pricer.model_name = "gemini-flash-latest"
        pricer.client.models.generate_content.side_effect = Exception("API Error")
        
        estimate = pricer.estimate_market_price(item)
        assert estimate.estimated_market_value == 0.0
        assert estimate.confidence_score == "LOW"

def test_market_pricer_enrich_auction_items():
    auction = Auction(
        auction_id="SUB-TEST-PRICER",
        url="https://subastas.boe.es/test",
        status="Active",
        valuation_amount=1000.0,
        minimum_bid=500.0,
        items=[
            ItemDetails(
                category="Electronics",
                brand="Apple",
                model="iPhone 13",
                description="Apple iPhone 13 128GB",
                quantity=2,
                handling_type=HandlingCategory.MANAGEABLE
            )
        ]
    )
    
    mock_estimate = MarketPriceEstimate(
        brand_model="Apple iPhone 13",
        estimated_market_value=450.0,
        market_price_min=400.0,
        market_price_max=500.0,
        confidence_score="HIGH",
        pricing_rationale="Wallapop active listings average 450 EUR",
        recommended_sales_channel="Wallapop"
    )
    
    with patch.object(MarketPricer, "__init__", return_value=None):
        pricer = MarketPricer.__new__(MarketPricer)
        pricer.estimate_market_price = MagicMock(return_value=mock_estimate)
        
        enriched = pricer.enrich_auction_items(auction)
        assert enriched.items[0].estimated_market_value == 450.0
        assert enriched.items[0].market_price_min == 400.0
        assert enriched.items[0].market_price_max == 500.0
        assert enriched.valuation is not None
        # EMV total = 450 * 2 = 900 EUR. EBP = 500 EUR. ETC = 50 EUR. ELC = 100 EUR. Total invest = 650 EUR. Net profit = 250 EUR. ROI = 38.46% (SILVER)
        assert enriched.valuation.tier == OpportunityTier.SILVER
