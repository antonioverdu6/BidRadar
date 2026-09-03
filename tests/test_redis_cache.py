import asyncio
import time
import pytest
from fastapi.testclient import TestClient
from src.api.server import app
from src.storage.redis_cache import RedisCacheManager, cache


def test_redis_cache_set_get():
    async def run_test():
        test_cache = RedisCacheManager()
        
        # 1. Test miss
        val = await test_cache.get("test_key_nonexistent")
        assert val is None

        # 2. Test set and hit
        success = await test_cache.set("test_key_1", "test_value_1", ttl_seconds=60)
        assert success is True

        hit = await test_cache.get("test_key_1")
        assert hit == "test_value_1"

        # 3. Test TTL expiration in memory fallback
        await test_cache.set("short_key", "short_val", ttl_seconds=1)
        time.sleep(1.1)
        expired = await test_cache.get("short_key")
        assert expired is None

    asyncio.run(run_test())


def test_redis_cache_json():
    async def run_test():
        test_cache = RedisCacheManager()
        data = {"name": "BidRadar", "status": "active", "items": [1, 2, 3]}

        # Set JSON
        res = await test_cache.set_json("test_json_key", data, ttl_seconds=300)
        assert res is True

        # Get JSON
        retrieved = await test_cache.get_json("test_json_key")
        assert retrieved == data
        assert retrieved["name"] == "BidRadar"

    asyncio.run(run_test())


def test_redis_cache_delete_and_clear():
    async def run_test():
        test_cache = RedisCacheManager()
        
        await test_cache.set("del_key_1", "val1")
        await test_cache.set("del_key_2", "val2")
        await test_cache.set("other_key", "val3")

        # Delete single key
        deleted = await test_cache.delete("del_key_1")
        assert deleted is True
        assert await test_cache.get("del_key_1") is None

        # Delete by pattern
        count = await test_cache.delete_pattern("del_key_*")
        assert count >= 1
        assert await test_cache.get("del_key_2") is None

        # Clear all
        await test_cache.clear()
        assert await test_cache.get("other_key") is None

    asyncio.run(run_test())


def test_redis_cache_stats():
    async def run_test():
        test_cache = RedisCacheManager()
        await test_cache.clear()

        await test_cache.set("stat_key", "stat_val")
        _ = await test_cache.get("stat_key")  # hit
        _ = await test_cache.get("missing_key")  # miss

        stats = test_cache.get_stats()
        assert "backend" in stats
        assert "hits" in stats
        assert "misses" in stats
        assert stats["hits"] >= 1
        assert stats["misses"] >= 1
        assert 0.0 <= stats["hit_rate"] <= 1.0

    asyncio.run(run_test())


def test_api_endpoints_with_cache():
    client = TestClient(app)

    # 1. Health check with cache telemetry
    health_resp = client.get("/health")
    assert health_resp.status_code == 200
    health_json = health_resp.json()
    assert health_json["status"] == "ok"
    assert "cache" in health_json

    # 2. Stats endpoint caching
    stats_resp1 = client.get("/api/v1/stats")
    assert stats_resp1.status_code == 200
    stats_resp2 = client.get("/api/v1/stats")
    assert stats_resp2.status_code == 200
    assert stats_resp1.json() == stats_resp2.json()

    # 3. Top opportunities endpoint caching
    opp_resp1 = client.get("/api/v1/opportunities/top?limit=5")
    assert opp_resp1.status_code == 200
    assert isinstance(opp_resp1.json(), list)

    opp_resp2 = client.get("/api/v1/opportunities/top?limit=5")
    assert opp_resp2.status_code == 200
    assert opp_resp1.json() == opp_resp2.json()

    # 4. Auctions endpoint caching
    auc_resp1 = client.get("/api/v1/auctions?limit=10")
    assert auc_resp1.status_code == 200
    assert isinstance(auc_resp1.json(), list)

    auc_resp2 = client.get("/api/v1/auctions?limit=10")
    assert auc_resp2.status_code == 200
    assert auc_resp1.json() == auc_resp2.json()
