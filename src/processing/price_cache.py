import json
import logging
from datetime import datetime, timedelta
from pathlib import Path
from typing import Dict, Any, Optional

logger = logging.getLogger(__name__)

class PriceCache:
    """Local file-based price cache system to eliminate redundant Gemini API calls."""

    CACHE_FILE = Path("storage/price_cache.json")
    DEFAULT_TTL_DAYS = 30

    def __init__(self, cache_file: Optional[Path] = None, ttl_days: int = DEFAULT_TTL_DAYS):
        self.cache_file = cache_file if cache_file is not None else self.CACHE_FILE
        self.ttl_days = ttl_days
        self.cache_file.parent.mkdir(parents=True, exist_ok=True)
        self._data: Dict[str, Dict[str, Any]] = self._load()

    def _load(self) -> Dict[str, Dict[str, Any]]:
        """Loads price cache from disk."""
        if not self.cache_file.exists():
            return {}
        try:
            with open(self.cache_file, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception as e:
            logger.warning(f"Failed to load price cache file {self.cache_file}: {e}")
            return {}

    def _save(self) -> None:
        """Saves current price cache to disk atomically."""
        try:
            with open(self.cache_file, "w", encoding="utf-8") as f:
                json.dump(self._data, f, indent=2, ensure_ascii=False)
        except Exception as e:
            logger.error(f"Failed to save price cache file {self.cache_file}: {e}")

    @staticmethod
    def normalize_key(brand: Optional[str], model: Optional[str], category: Optional[str]) -> str:
        """Generates a clean normalized cache key from item metadata."""
        b = (brand or "").strip().lower()
        m = (model or "").strip().lower()
        c = (category or "").strip().lower()
        raw = f"{b}_{m}_{c}".strip("_")
        return "".join(ch for ch in raw if ch.isalnum() or ch in "_-")

    def get(self, brand: Optional[str], model: Optional[str], category: Optional[str]) -> Optional[Dict[str, Any]]:
        """Retrieves non-expired cached market pricing if available."""
        key = self.normalize_key(brand, model, category)
        if not key or key not in self._data:
            return None

        entry = self._data[key]
        cached_at_str = entry.get("cached_at")
        if not cached_at_str:
            return None

        try:
            cached_at = datetime.fromisoformat(cached_at_str)
            if datetime.now() - cached_at > timedelta(days=self.ttl_days):
                logger.info(f"Price cache entry for '{key}' expired. Evicting.")
                del self._data[key]
                self._save()
                return None
            
            logger.info(f"Price cache HIT for item key '{key}'. (0 Tokens used)")
            return entry.get("pricing")
        except Exception as e:
            logger.warning(f"Error parsing cache entry date for '{key}': {e}")
            return None

    def set(self, brand: Optional[str], model: Optional[str], category: Optional[str], pricing_data: Dict[str, Any]) -> None:
        """Stores a new pricing estimate entry into the local price cache."""
        key = self.normalize_key(brand, model, category)
        if not key:
            return

        self._data[key] = {
            "cached_at": datetime.now().isoformat(),
            "pricing": pricing_data
        }
        self._save()
        logger.info(f"Saved market pricing entry to local price cache under key '{key}'.")
