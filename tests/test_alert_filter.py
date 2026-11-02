import pytest
from unittest.mock import patch
from src.core.models import Auction, ItemDetails, AuctionValuation, OpportunityTier, HandlingCategory
from src.alerts.alert_filter import AlertFilter
from src.core.config import Config

@pytest.fixture
def base_auction():
    return Auction(
        auction_id="SUB-FILTER-TEST",
        url="https://subastas.boe.es/test",
        status="Active",
        valuation_amount=10000.0,
        minimum_bid=5000.0,
        items=[
            ItemDetails(
                category="Electronics",
                brand="Apple",
                model="MacBook",
                description="MacBook Pro",
                quantity=1,
                handling_type=HandlingCategory.MANAGEABLE
            )
        ],
        valuation=AuctionValuation(
            expected_bid_price=5000.0,
            transaction_costs=500.0,
            logistics_costs=20.0,
            risk_contingency_costs=0.0,
            expected_net_profit=3000.0,
            roi=54.35,
            tier=OpportunityTier.GOLD
        )
    )

def test_alert_filter_passes_default(base_auction):
    should_send, reason = AlertFilter.should_alert(base_auction)
    assert should_send is True
    assert "satisfies all alert criteria" in reason

def test_alert_filter_max_bid_exceeded(base_auction):
    with patch.object(Config, "ALERT_MAX_BID", 3000.0):
        should_send, reason = AlertFilter.should_alert(base_auction)
        assert should_send is False
        assert "exceeds budget limit" in reason

def test_alert_filter_category_mismatch(base_auction):
    with patch.object(Config, "ALERT_ALLOWED_CATEGORIES", ["Vehicles", "Tools"]):
        should_send, reason = AlertFilter.should_alert(base_auction)
        assert should_send is False
        assert "do not match user category preferences" in reason

def test_alert_filter_category_match(base_auction):
    with patch.object(Config, "ALERT_ALLOWED_CATEGORIES", ["Electronics", "Tools"]):
        should_send, reason = AlertFilter.should_alert(base_auction)
        assert should_send is True

def test_alert_filter_allows_vehicles(base_auction):
    base_auction.items[0].category = "Vehicles"
    should_send, reason = AlertFilter.should_alert(base_auction)
    assert should_send is True
    assert "satisfies all alert criteria" in reason

def test_alert_filter_excludes_corporate_shares(base_auction):
    base_auction.items[0].description = "100 participaciones sociales de Empresa S.L."
    should_send, reason = AlertFilter.should_alert(base_auction)
    assert should_send is False
    assert "no corporate participations" in reason

def test_alert_filter_excludes_art_and_prints(base_auction):
    base_auction.items[0].description = "L.A.W French Nueva serie, impresiones limitadas a 30 ejemplares"
    base_auction.items[0].specifications = "Impresión en vinilo sobre aluminio"
    should_send, reason = AlertFilter.should_alert(base_auction)
    assert should_send is False
    assert "exclude subjective art & prints" in reason

def test_alert_filter_excludes_valuation_anomaly(base_auction):
    base_auction.valuation.roi = 1114185.0
    base_auction.valuation.expected_net_profit = 1949825.0
    base_auction.valuation.expected_bid_price = 150.0
    should_send, reason = AlertFilter.should_alert(base_auction)
    assert should_send is False
    assert "unrealistic anomaly" in reason
