import pytest
import tempfile
from pathlib import Path
from src.processing.price_cache import PriceCache
from src.processing.appraiser import Appraiser
from src.core.models import ItemDetails

def test_price_cache_hit_and_miss():
    with tempfile.NamedTemporaryFile(suffix=".json", delete=False) as tmp:
        cache_path = Path(tmp.name)

    cache = PriceCache(cache_file=cache_path, ttl_days=30)
    
    # 1. Test miss
    miss = cache.get("Dell", "Latitude 5420", "Electronics")
    assert miss is None

    # 2. Test set and hit
    cache.set("Dell", "Latitude 5420", "Electronics", {
        "brand_model": "Dell Latitude 5420",
        "estimated_market_value": 320.0,
        "market_price_min": 280.0,
        "market_price_max": 380.0,
        "confidence_score": "HIGH",
        "recommended_sales_channel": "Wallapop"
    })

    hit = cache.get("Dell", "Latitude 5420", "Electronics")
    assert hit is not None
    assert hit["estimated_market_value"] == 320.0
    assert hit["recommended_sales_channel"] == "Wallapop"

    if cache_path.exists():
        cache_path.unlink()

def test_heuristic_pre_screening():
    # Promising auction (valuation 10,000€, min bid 2,000€) -> Heuristic EMV 6,000€ -> High ROI
    assert Appraiser.is_promising_candidate(10000.0, 2000.0, "informática") is True

    # Non-promising auction (valuation 1,000€, min bid 950€) -> Heuristic EMV 500€ -> Negative ROI
    assert Appraiser.is_promising_candidate(1000.0, 950.0, "mobiliario") is False
