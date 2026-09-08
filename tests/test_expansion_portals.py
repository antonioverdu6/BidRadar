import asyncio
import pytest
from src.ingestion.connectors.surplex import SurplexClient
from src.ingestion.connectors.trademat import TradematClient
from src.ingestion.connectors.industrial_discount import IndustrialDiscountClient

def test_surplex_client_parse():
    sample_html = """
    <html>
    <body>
        <a href="/en/a/foreclosure-auction-massey-ferguson-tractors-A1-49197">5 Foreclosure auction Massey Ferguson tractors</a>
        <a href="/es/subastas.html">Ver todas las subastas</a>
        <a href="/en/a/piso-en-barcelona-1234">Piso en venta en Barcelona</a>
    </body>
    </html>
    """
    client = SurplexClient()
    results = client.parse_auction_list(sample_html)
    assert len(results) == 1
    raw = results[0]
    assert raw.portal_id == "surplex"
    assert raw.source_auction_id == "foreclosure-auction-massey-ferguson-tractors-A1-49197"
    assert "Massey Ferguson" in raw.title

def test_trademat_client_parse():
    sample_api_response = {
        "status": 200,
        "response": {
            "total": 2,
            "auctions_list": [
                {
                    "id": 688,
                    "type": "Maquinaria industrial CNC Bosch",
                    "price": 1200.0,
                    "province": "Burgos"
                },
                {
                    "id": 689,
                    "type": "Piso residencial 3 dormitorios",
                    "price": 85000.0,
                    "province": "Madrid"
                }
            ]
        }
    }
    client = TradematClient()
    results = client.parse_auction_api(sample_api_response)
    assert len(results) == 1
    raw = results[0]
    assert raw.portal_id == "trademat"
    assert raw.source_auction_id == "688"
    assert raw.starting_bid == 1200.0
    assert raw.location == "Burgos"

def test_industrial_discount_client_parse():
    sample_html = """
    <html>
    <body>
        <a href="/auctions/volkswagen-t-roc-car-10173/">Volkswagen T-Roc Car</a>
        <a href="/auctions/piso-vivienda-madrid-999/">Piso Vivienda Madrid</a>
        <a href="https://www.livechatinc.com/chat-with/12262239/">Chat with us</a>
    </body>
    </html>
    """
    client = IndustrialDiscountClient()
    results = client.parse_auction_list(sample_html)
    assert len(results) == 1
    raw = results[0]
    assert raw.portal_id == "industrial_discount"
    assert raw.source_auction_id == "volkswagen-t-roc-car-10173"
    assert "Volkswagen T-Roc" in raw.title
