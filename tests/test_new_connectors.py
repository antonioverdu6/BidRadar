import asyncio
import pytest
from src.ingestion.connectors.tgss import TgssClient
from src.ingestion.connectors.troostwijk import TroostwijkClient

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

