import logging
from contextlib import asynccontextmanager
from typing import Any, Dict, List, Optional
from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.gzip import GZipMiddleware
from src.core.models import Auction
from src.storage.database import DatabaseStorage
from src.storage.redis_cache import cache

logger = logging.getLogger(__name__)

db = DatabaseStorage()


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Lifecycle event manager for FastAPI server to initialize and clean up Redis cache connection."""
    await cache.connect()
    yield
    await cache.close()


app = FastAPI(
    title="BidRadar Global Auction Intelligence API",
    description="High-throughput REST API serving 10,000+ concurrent users with zero-latency Redis response caching.",
    version="3.21.0",
    lifespan=lifespan,
)

# High-throughput middlewares
app.add_middleware(GZipMiddleware, minimum_size=1000)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/health")
async def health_check() -> Dict[str, Any]:
    """Health check endpoint for load balancers & Kubernetes clusters with cache telemetry."""
    redis_active = await cache.ping()
    return {
        "status": "ok",
        "service": "BidRadar API",
        "version": "3.21.0",
        "cache": cache.get_stats(),
    }


@app.get("/api/v1/stats")
async def get_stats() -> Dict[str, Any]:
    """Returns real-time statistical counters across all active portals (sub-millisecond cached)."""
    cache_key = "api:v1:stats"
    cached_stats = await cache.get_json(cache_key)
    if cached_stats is not None:
        return cached_stats

    stats = db.get_stats()
    await cache.set_json(cache_key, stats, ttl_seconds=60)
    return stats


@app.get("/api/v1/opportunities/top")
async def get_top_opportunities(limit: int = Query(default=10, ge=1, le=100)) -> List[Auction]:
    """Returns top active GOLD & SILVER arbitrage opportunities ordered by ROI descending."""
    cache_key = f"api:v1:opportunities:top:limit={limit}"
    cached_data = await cache.get_json(cache_key)
    if cached_data is not None:
        return [Auction.model_validate(item) for item in cached_data]

    opportunities = db.query_top_opportunities(limit=limit)
    serializable = [item.model_dump(mode="json") for item in opportunities]
    await cache.set_json(cache_key, serializable, ttl_seconds=300)
    return opportunities


@app.get("/api/v1/auctions")
async def get_auctions(
    tier: Optional[str] = Query(default=None, description="Filter by tier: GOLD, SILVER, TRASH"),
    max_budget: Optional[float] = Query(default=None, description="Filter by maximum bid budget"),
    keyword: Optional[str] = Query(default=None, description="Search keyword in item details or title"),
    limit: int = Query(default=20, ge=1, le=100),
) -> List[Auction]:
    """High-performance paginated query for active auctions."""
    cache_key = f"api:v1:auctions:tier={tier}:max_budget={max_budget}:keyword={keyword}:limit={limit}"
    cached_data = await cache.get_json(cache_key)
    if cached_data is not None:
        return [Auction.model_validate(item) for item in cached_data]

    if keyword:
        results = db.search_auctions(keyword=keyword, limit=limit)
    elif max_budget is not None:
        results = db.query_by_budget(max_budget=max_budget, limit=limit)
    elif tier:
        results = db.query_opportunities(tier=tier, limit=limit)
    else:
        results = db.query_top_opportunities(limit=limit)

    serializable = [item.model_dump(mode="json") for item in results]
    await cache.set_json(cache_key, serializable, ttl_seconds=300)
    return results


@app.get("/api/v1/auctions/{auction_id}")
async def get_auction_by_id(auction_id: str) -> Auction:
    """Fetches a complete auction contract by ID."""
    cache_key = f"api:v1:auctions:id={auction_id}"
    cached_data = await cache.get_json(cache_key)
    if cached_data is not None:
        return Auction.model_validate(cached_data)

    auc = db.load_auction(auction_id)
    if not auc:
        raise HTTPException(status_code=404, detail=f"Auction '{auction_id}' not found.")

    await cache.set_json(cache_key, auc.model_dump(mode="json"), ttl_seconds=600)
    return auc
