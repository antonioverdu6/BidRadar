import pytest
from src.ingestion.boe_parser import BoeParser

def test_clean_currency():
    assert BoeParser._clean_currency("1.234,56 €") == 1234.56
    assert BoeParser._clean_currency("500 €") == 500.00
    assert BoeParser._clean_currency("12.500.300,99 €") == 12500300.99
    assert BoeParser._clean_currency("0,00 €") == 0.0
    assert BoeParser._clean_currency("") == 0.0

def test_parse_auction_detail():
    mock_html = """
    <table>
        <tr>
            <th>Valor subasta</th>
            <td>10.000,00 €</td>
        </tr>
        <tr>
            <th>Cantidad reclamada</th>
            <td>2.500,00 €</td>
        </tr>
        <tr>
            <th>Puja mínima</th>
            <td>500,00 €</td>
        </tr>
        <tr>
            <th>Importe del depósito</th>
            <td>500,00 €</td>
        </tr>
        <tr>
            <th>Identificador</th>
            <td>SUB-JA-2026-123456</td>
        </tr>
        <tr>
            <th>Estado</th>
            <td>Convocada</td>
        </tr>
    </table>
    """
    data = BoeParser.parse_auction_detail(mock_html)
    assert data["valuation_amount"] == 10000.0
    assert data["claim_amount"] == 2500.0
    assert data["minimum_bid"] == 500.0
    assert data["deposit_amount"] == 500.0
    assert data["auction_id"] == "SUB-JA-2026-123456"
    assert data["status"] == "Convocada"

def test_parse_auction_list():
    mock_html = """
    <ul>
        <li class="resultado-busqueda">
            <a href="./detalleSubasta.php?idSub=SUB-NV-2026-0001&idBus=123">SUBASTA SUB-NV-2026-0001</a>
        </li>
        <li class="resultado-busqueda">
            <a href="./detalleSubasta.php?idSub=SUB-NV-2026-0002&idBus=123">SUBASTA SUB-NV-2026-0002</a>
        </li>
    </ul>
    """
    auctions = BoeParser.parse_auction_list(mock_html)
    assert len(auctions) == 2
    assert auctions[0]["auction_id"] == "SUB-NV-2026-0001"
    assert auctions[1]["auction_id"] == "SUB-NV-2026-0002"

def test_extract_bienes_url():
    mock_html = """
    <div class="pestanias">
        <a href="./detalleSubasta.php?idSub=SUB-123&ver=1">General</a>
        <a href="./detalleSubasta.php?idSub=SUB-123&ver=3">Bienes</a>
    </div>
    """
    url = BoeParser.extract_bienes_url(mock_html)
    assert url == "./detalleSubasta.php?idSub=SUB-123&ver=3"

def test_extract_next_page_url():
    mock_html = """
    <div class="paginar">
        <a href="subastas_ava.php?accion=Mas&id_busqueda=token-50-50">Pág. siguiente</a>
    </div>
    """
    url = BoeParser.extract_next_page_url(mock_html)
    assert url == "subastas_ava.php?accion=Mas&id_busqueda=token-50-50"

def test_extract_next_page_url_none():
    mock_html = "<div class='paginar'>No next link</div>"
    assert BoeParser.extract_next_page_url(mock_html) is None


