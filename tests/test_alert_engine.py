import pytest
from unittest.mock import patch, MagicMock
from src.core.models import Auction, ItemDetails, AuctionValuation, OpportunityTier, LiquidityCategory
from src.alerts.alert_engine import AlertEngine

def test_format_auction_message():
    auction = Auction(
        auction_id="SUB-JA-2026-TEST",
        url="https://subastas.boe.es/test",
        status="Active",
        valuation_amount=1000.0,
        items=[
            ItemDetails(
                category="Electronics",
                brand="Apple",
                model="MacBook Pro",
                specifications="16GB RAM 512GB SSD",
                description="Laptop in good condition",
                quantity=1,
                estimated_market_value=1200.0,
                liquidity=LiquidityCategory.HIGH
            )
        ],
        valuation=AuctionValuation(
            expected_bid_price=500.0,
            transaction_costs=50.0,
            logistics_costs=20.0,
            expected_net_profit=630.0,
            roi=110.5,
            tier=OpportunityTier.GOLD
        )
    )
    
    msg = AlertEngine.format_auction_message(auction)
    assert "🥇" in msg
    assert "GOLD" in msg
    assert "SUB-JA-2026-TEST" in msg
    assert "Apple MacBook Pro" in msg
    assert "110.5%" in msg

def test_alert_engine_no_tokens():
    import asyncio
    with patch.dict("os.environ", {"TELEGRAM_BOT_TOKEN": "", "TELEGRAM_CHAT_ID": ""}):
        engine = AlertEngine(bot_token="", chat_id="")
        auction = Auction(
            auction_id="TEST",
            url="http://test",
            status="Active",
            valuation=AuctionValuation(tier=OpportunityTier.GOLD)
        )
        success = asyncio.run(engine.send_auction_alert(auction))
        assert success is False
