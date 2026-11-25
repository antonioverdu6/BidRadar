import pytest
from src.ingestion.connectors.activos_concursales import ActivosConcursalesClient
from src.ingestion.connectors.aeat import AeatClient
from src.ingestion.connectors.pnsd import PnsdClient

def test_activos_concursales_parser():
    client = ActivosConcursalesClient()
    sample_html = """
    <html>
      <body>
        <div class="card-subasta">
            <h2><a href="/subasta/lote-201">Lote 201: 50 Ordenadores HP ProBook</a></h2>
            <div class="precio">500,00 €</div>
            <div class="provincia">Madrid</div>
        </div>
        <div class="card-subasta">
            <h2><a href="/subasta/piso-99">Piso de 80m2 en Valencia</a></h2>
            <div class="precio">120.000,00 €</div>
        </div>
      </body>
    </html>
    """
    results = client.parse_auction_list(sample_html)
    assert len(results) == 1
    assert results[0].portal_id == "activos_concursales"
    assert results[0].source_auction_id == "ACTIVOSCONCURSALES-lote-201"
    assert "ProBook" in results[0].title
    assert results[0].starting_bid == 500.0

def test_aeat_parser():
    client = AeatClient()
    sample_html = """
    <html>
      <body>
        <div class="item-subasta">
            <h3><a href="/Sede/subasta?ref=AEAT-9901">Subasta 9901: Lote de Herramientas Industriales</a></h3>
            <div class="precio">750,00 €</div>
            <div class="delegacion">Barcelona</div>
        </div>
        <div class="item-subasta">
            <h3><a href="/Sede/subasta?ref=AEAT-9902">Chalet independiente en Sevilla</a></h3>
            <div class="precio">200.000,00 €</div>
        </div>
      </body>
    </html>
    """
    results = client.parse_auction_list(sample_html)
    assert len(results) == 1
    assert results[0].portal_id == "aeat"
    assert results[0].source_auction_id == "AEAT-9901"
    assert "Herramientas" in results[0].title
    assert results[0].starting_bid == 750.0

def test_pnsd_parser():
    client = PnsdClient()
    sample_html = """
    <html>
      <body>
        <div class="item-subasta">
            <h2><a href="/ciudadanos/subastas/lote.htm?id=PNSD-550">Lote 550: 10 Equipos de Sonido Profesional y Dj</a></h2>
            <div class="precio">300,00 €</div>
            <div class="provincia">Málaga</div>
        </div>
        <div class="item-subasta">
            <h2><a href="/ciudadanos/subastas/lote.htm?id=PNSD-551">Finca rústica en Toledo</a></h2>
            <div class="precio">80.000,00 €</div>
        </div>
      </body>
    </html>
    """
    results = client.parse_auction_list(sample_html)
    assert len(results) == 1
    assert results[0].portal_id == "pnsd"
    assert results[0].source_auction_id == "PNSD-550"
    assert "Sonido" in results[0].title
    assert results[0].starting_bid == 300.0


def test_pnsd_relative_url_resolution():
    client = PnsdClient()
    sample_html = """
    <html><body>
        <a href="../../../delegacionGobiernoPNSD/fondoBienesDecomisados/proximas/2026_SubElec7(vehic)/home.htm">Subasta pública electrónica 7/2026 (Vehículos)</a>
        <a href="../../../delegacionGobiernoPNSD/fondoBienesDecomisados/proximas/2025_SubInmuebles_Segipsa/Subasta_Suspendida_.pdf">SUSPENDIDA</a>
        <a href="../../../delegacionGobiernoPNSD/fondoBienesDecomisados/proximas/2026_SubElec4_(cuadros)/home.htm">Subasta pública electrónica 4/2026 (Cuadros)</a>
    </body></html>
    """
    results = client.parse_auction_list(sample_html)
    assert len(results) == 1
    assert results[0].url == "https://pnsd.sanidad.gob.es/delegacionGobiernoPNSD/fondoBienesDecomisados/proximas/2026_SubElec7(vehic)/home.htm"
    assert results[0].source_auction_id == "PNSD-2026_SubElec7(vehic)"
