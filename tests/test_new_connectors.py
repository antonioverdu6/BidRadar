import asyncio
import pytest
from src.ingestion.connectors.tgss import TgssClient
from src.ingestion.connectors.troostwijk import TroostwijkClient
from src.utils.http_client import TGSS_SEARCH_URL

def test_tgss_client_parse():
    async def run_test():
        sample_html = """
        <html>
        <body>
            <div class="item-subasta">
                <h3>Lote de 10 Laptops Lenovo ThinkPad</h3>
                <a href="/subasta?id=12345">Ver detalle</a>
                <div class="descripcion">10 ordenadores portátiles de oficina en perfecto estado</div>
                <div class="precio">1.500,00 €</div>
                <div class="provincia">Madrid</div>
            </div>
            <div class="item-subasta">
                <h3>Finca Urbana en Madrid</h3>
                <a href="/subasta?id=99999">Ver detalle</a>
            </div>
        </body>
        </html>
        """
        client = TgssClient()
        results = client.parse_auction_list(sample_html)
        assert len(results) == 1
        raw = results[0]
        assert raw.portal_id == "tgss"
        assert raw.source_auction_id == "TGSS-12345"
        assert "Lenovo" in raw.title
        assert raw.starting_bid == 1500.0
        await client.close()

    asyncio.run(run_test())

def test_tgss_table_parser():
    async def run_test():
        sample_html = """
        <html>
        <body>
            <table>
                <caption>Resto de Bienes Muebles - ALICANTE - (02/11/2026)</caption>
                <tr>
                    <th>Razón</th>
                    <th>Modelo</th>
                    <th>Importe Tasación</th>
                    <th>Importe Cargas</th>
                    <th>LoteNº</th>
                    <th>TipoEnajenac.</th>
                    <th>Fecha Subasta</th>
                </tr>
                <tr>
                    <td><a href="/subastas/SubaSeControladorInter?opcion=13&EMB_ID=17&opcion2=1&tipoOperacion=1">RECTIFICADORA KAIR T650</a></td>
                    <td>KAIR T650</td>
                    <td>3.355,53 €</td>
                    <td>Sin Carga</td>
                    <td>Lote 1</td>
                    <td>2.500,00 €</td>
                    <td>18/11/2026 09:30</td>
                </tr>
                <tr>
                    <td><a href="/subastas/SubaSeControladorInter?opcion=13&EMB_ID=99&opcion2=1&tipoOperacion=1">Finca Rustica en Elda</a></td>
                    <td>-</td>
                    <td>50.000,00 €</td>
                    <td>Sin Carga</td>
                    <td>Lote 2</td>
                    <td>40.000,00 €</td>
                    <td>18/11/2026 10:00</td>
                </tr>
            </table>
        </body>
        </html>
        """
        client = TgssClient()
        results = client.parse_auction_list(sample_html)
        assert len(results) == 1
        raw = results[0]
        assert raw.portal_id == "tgss"
        assert raw.source_auction_id == "TGSS-17"
        assert raw.url == TGSS_SEARCH_URL
        assert "EMB_ID=17" in raw.raw_payload.get("detail_url", "")
        assert "RECTIFICADORA" in raw.title
        assert raw.location == "ALICANTE"
        assert raw.category_hint == "Resto de Bienes Muebles"
        assert raw.valuation_amount == 3355.53
        assert raw.starting_bid == 2500.0
        assert raw.end_date.year == 2026
        assert raw.end_date.month == 11
        assert raw.end_date.day == 18
        assert "KAIR T650" in raw.description
        assert "Sin Carga" in raw.description

        detail_html = """
        <html><body>
        <dl class="datos">
            <dt><strong>Matrícula:</strong></dt><dd>1854LRF</dd>
            <dt><strong>Lugar:</strong></dt><dd>CL MAYOR 3 ALICANTE/ALACANT</dd>
            <dt><strong>Unidad de Recaudación Ejecutiva:</strong></dt><dd>01</dd>
            <dt><strong>Expediente:</strong></dt><dd>03 01 22 001748</dd>
        </dl>
        </body></html>
        """
        details = TgssClient.parse_auction_detail(detail_html)
        assert details["Expediente"] == "03 01 22 001748"
        assert details["Lugar"] == "CL MAYOR 3 ALICANTE/ALACANT"
        assert details["Unidad de Recaudación Ejecutiva"] == "01"
        await client.close()

    asyncio.run(run_test())

def test_troostwijk_client_parse():
    async def run_test():
        sample_html = """
        <html>
        <body>
            <div class="auction-card">
                <h3>Lote de Maquinaria CNC Siemens</h3>
                <a href="/es/lote/cnc-siemens-987">Ver lote</a>
                <div class="description">Torno CNC industrial modelo 2022</div>
                <div class="price">4.500,00 €</div>
                <div class="location">Barcelona</div>
            </div>
            <div class="auction-card">
                <h3>Piso Residencial 90m2</h3>
                <a href="/es/lote/piso-999">Ver inmueble</a>
            </div>
        </body>
        </html>
        """
        client = TroostwijkClient()
        results = client.parse_auction_list(sample_html)
        assert len(results) == 1
        raw = results[0]
        assert raw.portal_id == "troostwijk"
        assert raw.source_auction_id == "TROOSTWIJK-cnc-siemens-987"
        assert "Siemens" in raw.title
        assert raw.starting_bid == 4500.0
        await client.close()

    asyncio.run(run_test())

