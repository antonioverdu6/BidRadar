import asyncio
import pytest
from src.storage.redis_cache import RedisCacheManager
from src.ingestion.connectors.european_connectors import ZollParser, EncheresParser, ZollClient, EncheresPubliquesClient


def test_redis_cache_manager_memory_fallback():
    async def run_test():
        cache = RedisCacheManager()
        await cache.set("test_key", "test_val", ttl_seconds=60)
        res = await cache.get("test_key")
        assert res == "test_val"

        await cache.set_json("test_json", {"key": "value"}, ttl_seconds=60)
        data = await cache.get_json("test_json")
        assert data == {"key": "value"}

    asyncio.run(run_test())


def test_zoll_parser():
    sample_html = """
    <div class="artikel">
        <a class="title" href="/auktion/item/123">Lote de 10 portátiles Dell Latitude</a>
        <span class="preis"> 500,00 € </span>
    </div>
    """
    items = ZollParser.parse_auction_list(sample_html)
    assert len(items) == 1
    assert items[0]["title"] == "Lote de 10 portátiles Dell Latitude"
    assert items[0]["starting_bid"] == 500.0
    assert items[0]["country"] == "DE"


def test_encheres_parser():
    sample_html = """
    <div class="fiche-bien">
        <h2 class="title"><a href="/item/456">Lot informatique HP Workstation</a></h2>
        <span class="mise-a-prix"> 1 200,00 € </span>
    </div>
    """
    items = EncheresParser.parse_auction_list(sample_html)
    assert len(items) == 1
    assert items[0]["title"] == "Lot informatique HP Workstation"
    assert items[0]["country"] == "FR"


def test_european_connectors_init():
    zoll = ZollClient()
    assert zoll.portal_id == "zoll_de"
    assert zoll.country_code == "DE"

    encheres = EncheresPubliquesClient()
    assert encheres.portal_id == "encheres_fr"
    assert encheres.country_code == "FR"
