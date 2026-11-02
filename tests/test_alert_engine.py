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

def test_format_product_message():
    auction = Auction(
        auction_id="SUB-JA-2026-TEST",
        url="https://subastas.boe.es/test",
        status="Active",
        valuation_amount=1000.0,
        valuation=AuctionValuation(
            expected_bid_price=500.0,
            transaction_costs=50.0,
            logistics_costs=20.0,
            expected_net_profit=630.0,
            roi=110.5,
            tier=OpportunityTier.GOLD
        )
    )
    item = ItemDetails(
        category="Electronics",
        brand="Apple",
        model="MacBook Pro",
        specifications="16GB RAM 512GB SSD",
        description="Laptop in good condition",
        quantity=1,
        estimated_market_value=1200.0,
        market_price_min=1000.0,
        market_price_max=1400.0,
        liquidity=LiquidityCategory.HIGH
    )
    msg = AlertEngine.format_product_message(auction, item, idx=1, total_items=2)
    assert "🥇" in msg
    assert "GOLD • ÍTEM 1/2" in msg
    assert "SUB-JA-2026-TEST" in msg
    assert "Apple MacBook Pro" in msg
    assert "1,200.00 €" in msg
    assert "110.5%" in msg

@pytest.mark.anyio
async def test_send_auction_alert_delivers_per_product():
    auction = Auction(
        auction_id="SUB-MULTI-PRODUCT",
        url="https://subastas.boe.es/test",
        status="Active",
        valuation_amount=2000.0,
        items=[
            ItemDetails(brand="Dell", model="XPS 15", category="Electronics", description="Laptop Dell XPS 15", quantity=1),
            ItemDetails(brand="HP", model="LaserJet", category="Electronics", description="Impresora HP LaserJet", quantity=2)
        ],
        valuation=AuctionValuation(
            expected_bid_price=600.0,
            expected_net_profit=800.0,
            roi=133.0,
            tier=OpportunityTier.GOLD
        )
    )
    engine = AlertEngine(bot_token="fake_bot_token", chat_id="123456")

    with patch("httpx.AsyncClient.post") as mock_post:
        mock_post.return_value.raise_for_status = MagicMock()
        mock_post.return_value.status_code = 200

        success = await engine.send_auction_alert(auction)
        assert success is True
        # Must be called once per product in the lot (2 items -> 2 calls)
        assert mock_post.call_count == 2
