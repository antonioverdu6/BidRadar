import pytest
from unittest.mock import patch, MagicMock
from src.core.models import Auction, ItemDetails, AuctionValuation, OpportunityTier, LiquidityCategory
from src.alerts.alert_engine import AlertEngine
from src.utils.http_client import TGSS_GUIDED_SEARCH_URL, TGSS_SEARCH_URL, resolve_portal_url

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


def test_resolve_portal_url_repairs_tgss_and_trademat():
    assert (
        resolve_portal_url("https://www.subastastrademat.com/subasta/688", "trademat")
        == "https://www.subastastrademat.com/producto/688"
    )
    assert (
        resolve_portal_url("https://www.subastastrademat.com/producto/688", "trademat")
        == "https://www.subastastrademat.com/producto/688"
    )
    assert (
        resolve_portal_url("https://w6.seg-social.es/subastas/SubaSeControladorInter?opcion=13&EMB_ID=17", "tgss")
        == TGSS_SEARCH_URL
    )
    assert (
        resolve_portal_url("https://w6.seg-social.es/subastas/SubaSeControladorInter?opcion=5", "tgss")
        == TGSS_SEARCH_URL
    )
    assert (
        resolve_portal_url(TGSS_GUIDED_SEARCH_URL, "tgss")
        == TGSS_GUIDED_SEARCH_URL
    )
    assert (
        resolve_portal_url("https://pnsd.sanidad.gob.es../../../delegacionGobiernoPNSD/fondoBienesDecomisados/proximas/2026_SubElec7(vehic)/home.htm", "pnsd")
        == "https://pnsd.sanidad.gob.es/delegacionGobiernoPNSD/fondoBienesDecomisados/proximas/2026_SubElec7(vehic)/home.htm"
    )


@pytest.mark.anyio
async def test_tgss_alert_uses_stateless_search_urls():
    auction = Auction(
        auction_id="TGSS-17",
        portal_id="tgss",
        portal_name="TGSS",
        url="https://w6.seg-social.es/subastas/SubaSeControladorInter?opcion=13&EMB_ID=17&opcion2=1&tipoOperacion=1",
        location="ALICANTE",
        source_title="FORD FOCUS (1944BXR)",
        source_details="FORD FOCUS (1944BXR). Modelo/Matrícula: 1944BXR. Lote: 1. Expediente: 03 01 22 001748. Lugar: CL MAYOR 3 ALICANTE",
        status="Active",
        valuation_amount=6500.0,
        items=[
            ItemDetails(
                category="Vehicles",
                brand="FIAT",
                model="SCUDO",
                description="Furgoneta FIAT SCUDO",
                quantity=1,
                estimated_market_value=11000.0,
            )
        ],
        valuation=AuctionValuation(
            expected_bid_price=3250.0,
            expected_net_profit=6000.0,
            roi=150.0,
            tier=OpportunityTier.GOLD,
        ),
    )
    msg = AlertEngine.format_product_message(auction, auction.items[0])
    assert TGSS_SEARCH_URL in msg
    assert "1944BXR" in msg
    assert "03 01 22 001748" in msg
    assert "ALICANTE" in msg
    assert "opcion=13" not in msg
    assert "opcion=5" not in msg

    engine = AlertEngine(bot_token="fake_bot_token", chat_id="123456")
    with patch("src.alerts.telegraph_publisher.TelegraphPublisher.create_auction_page", return_value=None):
        with patch("httpx.AsyncClient.post") as mock_post:
            mock_post.return_value.raise_for_status = MagicMock()
            mock_post.return_value.status_code = 200
            success = await engine.send_auction_alert(auction)
            assert success is True
            sent_payload = mock_post.call_args.kwargs["json"]
            button_urls = [btn["url"] for row in sent_payload["reply_markup"]["inline_keyboard"] for btn in row]
            assert TGSS_SEARCH_URL in button_urls
            assert TGSS_GUIDED_SEARCH_URL in button_urls
            assert all("opcion=5" not in u and "opcion=13" not in u for u in button_urls)
