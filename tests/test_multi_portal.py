import pytest
from src.core.models import RawAuction
from src.ingestion.connectors.eactivos import EActivosClient
from src.ingestion.connectors.gobid import GobidClient

def test_raw_auction_instantiation():
    raw = RawAuction(
        portal_id="eactivos",
        source_auction_id="subasta_123",
        url="https://www.e-activos.com/subasta/subasta_123",
        title="Lote de ordenadores HP i7 y teclados",
        description="Lote compuesto por 15 ordenadores HP i7 de oficina",
        category_hint="Informática",
        starting_bid=150.0,
        location="Madrid"
    )
    assert raw.portal_id == "eactivos"
    assert raw.source_auction_id == "subasta_123"
    assert raw.starting_bid == 150.0

def test_eactivos_parser_tangible_filter():
    client = EActivosClient()
    sample_html = """
    <html>
      <body>
        <div class="card-subasta">
            <h2><a href="/subasta/101">Lote 1: 10 Servidores Dell PowerEdge</a></h2>
            <div class="price">250,00 €</div>
            <div class="location">Barcelona</div>
        </div>
        <div class="card-subasta">
            <h2><a href="/subasta/102">Piso residencial en Madrid 90m2</a></h2>
            <div class="price">150.000,00 €</div>
        </div>
      </body>
    </html>
    """
    results = client.parse_auction_list(sample_html)
    assert len(results) == 1
    assert results[0].source_auction_id == "101"
    assert "Dell PowerEdge" in results[0].title
    assert results[0].starting_bid == 250.0

def test_gobid_parser_tangible_filter():
    client = GobidClient()
    sample_html = """
    <html>
      <body>
        <div class="auction-item">
            <h3 class="title">Torno de CNC y Fresadora Industrial</h3>
            <a href="/es/subastas/lote-cnc-502">Ver Lote</a>
            <span class="price">1.200,00 €</span>
        </div>
        <div class="auction-item">
            <h3 class="title">Nave industrial en Polígono El Oliveral</h3>
            <a href="/es/subastas/nave-101">Ver Lote</a>
            <span class="price">300.000,00 €</span>
        </div>
      </body>
    </html>
    """
    results = client.parse_auction_list(sample_html)
    assert len(results) == 1
    assert results[0].portal_id == "gobid"
    assert results[0].source_auction_id == "lote-cnc-502"
    assert "Torno" in results[0].title
    assert results[0].starting_bid == 1200.0
