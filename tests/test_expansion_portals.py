import asyncio
import pytest
from src.ingestion.connectors.surplex import SurplexClient
from src.ingestion.connectors.trademat import TradematClient
from src.ingestion.connectors.industrial_discount import IndustrialDiscountClient

def test_surplex_client_parse():
    sample_html = """
    <html>
    <body>
        <a href="/en/a/foreclosure-auction-massey-ferguson-tractors-A1-49197">211Foreclosure auction Massey Ferguson tractors</a>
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
    assert raw.title == "Foreclosure auction Massey Ferguson tractors"

def test_trademat_client_parse():
    sample_api_response = {
        "status": 200,
        "response": {
            "total": 4,
            "auctions_list": [
                {
                    "id": 688,
                    "status": "Initiated",
                    "type": "Maquinaria industrial CNC Bosch",
                    "name": "VENTA DIRECTA: MAQUINARIA EN BURGOS",
                    "description": "Centro de mecanizado CNC en buen estado",
                    "price": 1200.0,
                    "deposit": 120.0,
                    "fee": 5.0,
                    "address": "Polígono Industrial Allenduero",
                    "end_date": "2027-12-15T12:00:00Z",
                    "province": "Burgos",
                    "conditions": "/pic/auctions/test.pdf",
                    "archives": [{"archive_type_id": 2, "path": "/pic/actives/test.jpg"}]
                },
                {
                    "id": 689,
                    "status": "Initiated",
                    "type": "Piso residencial 3 dormitorios",
                    "price": 85000.0,
                    "province": "Madrid"
                },
                {
                    "id": 700,
                    "status": "Initiated",
                    "type": "Lote informática oficinas",
                    "price": 500.0,
                    "province": "Valencia",
                    "auctions": [{"id": 1}, {"id": 2}]
                },
                {
                    "id": 701,
                    "status": "Win",
                    "type": "Maquinaria industrial cerrada",
                    "price": 900.0,
                    "province": "Madrid"
                }
            ]
        }
    }
    client = TradematClient()
    results = client.parse_auction_api(sample_api_response)
    assert len(results) == 2
    raw = results[0]
    assert raw.portal_id == "trademat"
    assert raw.source_auction_id == "688"
    assert raw.title == "VENTA DIRECTA: MAQUINARIA EN BURGOS"
    assert raw.url == "https://www.subastastrademat.com/producto/688"
    assert raw.image_url == "https://www.subastastrademat.com/pic/actives/test.jpg"
    assert raw.pdf_urls == ["https://www.subastastrademat.com/pic/auctions/test.pdf"]
    assert raw.starting_bid == 1200.0
    assert raw.deposit_amount == 120.0
    assert raw.location == "Burgos"
    assert "Centro de mecanizado CNC" in raw.description
    assert "Polígono Industrial Allenduero" in raw.description
    assert results[1].url == "https://www.subastastrademat.com/pack/700"

def test_industrial_discount_client_parse():
    sample_html = """
    <html>
    <body>
        <a href="/auctions/volkswagen-t-roc-car-10173/">Volkswagen T-Roc CarLearn more</a>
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
    assert raw.title == "Volkswagen T-Roc Car"
