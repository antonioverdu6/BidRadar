import fnmatch
import json
import logging
import os
import time
from typing import Any, Dict, List, Optional, Tuple

logger = logging.getLogger(__name__)


class RedisCacheManager:
    """Async Redis caching manager with in-memory dictionary fallback for zero-latency 10k-user API serving.

    Provides high-throughput sub-millisecond caching using redis.asyncio, with seamless automatic failover
    to an in-memory TTL-aware cache if Redis is unavailable or disconnected.
    """

    def __init__(self, redis_url: Optional[str] = None) -> None:
        self.redis_url: str = redis_url or os.getenv("REDIS_URL", "redis://localhost:6379/0")
        # In-memory fallback format: key -> (value_str, expire_timestamp_or_none)
        self._memory_cache: Dict[str, Tuple[str, Optional[float]]] = {}
        self._redis_client: Any = None
        self._is_redis_available: bool = False
        self._hits: int = 0
        self._misses: int = 0
        self._init_redis()

    def _init_redis(self) -> None:
        """Attempts to initialize the async Redis connection client."""
        try:
            import redis.asyncio as aioredis

            self._redis_client = aioredis.from_url(
                self.redis_url,
                socket_timeout=1.0,
                socket_connect_timeout=1.0,
                decode_responses=True,
            )
            self._is_redis_available = True
            logger.info(f"Initialized RedisCacheManager targeting '{self.redis_url}'.")
        except Exception as e:
            logger.warning(
                f"Redis client disabled ({e}). Operating under high-performance in-memory fallback."
            )
            self._redis_client = None
            self._is_redis_available = False

    async def connect(self) -> bool:
        """Connects to Redis server and verifies connection via ping."""
        if not self._redis_client:
            self._init_redis()
        if self._redis_client:
            try:
                pong = await self._redis_client.ping()
                if pong:
                    self._is_redis_available = True
                    logger.info("Successfully connected to Redis server.")
                    return True
            except Exception as e:
                logger.warning(f"Redis connect/ping failed ({e}). Operating under in-memory cache fallback.")
                self._is_redis_available = False
        return False

    async def ping(self) -> bool:
        """Checks if Redis connection is active and healthy."""
        if self._is_redis_available and self._redis_client:
            try:
                pong = await self._redis_client.ping()
                return bool(pong)
            except Exception:
                self._is_redis_available = False
                return False
        return False

    async def get(self, key: str) -> Optional[str]:
        """Gets a cached string value by key."""
        if self._is_redis_available and self._redis_client:
            try:
                val = await self._redis_client.get(key)
                if val is not None:
                    self._hits += 1
                    return val if isinstance(val, str) else val.decode("utf-8")
            except Exception as e:
                logger.warning(f"Redis GET failed for key '{key}': {e}. Falling back to in-memory cache.")
                self._is_redis_available = False

        # In-memory fallback lookup
        if key in self._memory_cache:
            val, expire_at = self._memory_cache[key]
            if expire_at is not None and time.time() > expire_at:
                del self._memory_cache[key]
            else:
                self._hits += 1
                return val

        self._misses += 1
        return None

    async def set(self, key: str, value: str, ttl_seconds: int = 300) -> bool:
        """Sets a cached string value with Time-To-Live (TTL)."""
        expire_at = (time.time() + ttl_seconds) if ttl_seconds > 0 else None
        self._memory_cache[key] = (value, expire_at)

        if self._is_redis_available and self._redis_client:
            try:
                if ttl_seconds > 0:
                    await self._redis_client.set(key, value, ex=ttl_seconds)
                else:
                    await self._redis_client.set(key, value)
            except Exception as e:
                logger.warning(f"Redis SET failed for key '{key}': {e}. Operating under in-memory cache fallback.")
                self._is_redis_available = False

        return True

    async def get_json(self, key: str) -> Optional[Any]:
        """Gets a cached JSON object by key."""
        val = await self.get(key)
        if val is not None:
            try:
                return json.loads(val)
            except Exception as e:
                logger.error(f"Error parsing JSON from cache for key '{key}': {e}")
                return None
        return None

    async def set_json(self, key: str, value: Any, ttl_seconds: int = 300) -> bool:
        """Sets a cached JSON object with Time-To-Live (TTL)."""
        try:
            dumped = json.dumps(value)
            return await self.set(key, dumped, ttl_seconds=ttl_seconds)
        except Exception as e:
            logger.error(f"Error serializing JSON for key '{key}': {e}")
            return False

    async def delete(self, key: str) -> bool:
        """Deletes a specific key from cache."""
        in_memory_deleted = False
        if key in self._memory_cache:
            del self._memory_cache[key]
            in_memory_deleted = True

        redis_deleted = False
        if self._is_redis_available and self._redis_client:
            try:
                res = await self._redis_client.delete(key)
                redis_deleted = bool(res > 0)
            except Exception as e:
                logger.warning(f"Redis DELETE failed for key '{key}': {e}.")
                self._is_redis_available = False

        return in_memory_deleted or redis_deleted

    async def delete_pattern(self, pattern: str) -> int:
        """Deletes keys matching a glob pattern from memory and Redis cache."""
        deleted_count = 0

        # Memory cache clean
        memory_keys_to_del = [k for k in self._memory_cache.keys() if fnmatch.fnmatch(k, pattern)]
        for k in memory_keys_to_del:
            del self._memory_cache[k]
            deleted_count += 1

        # Redis cache clean
        if self._is_redis_available and self._redis_client:
            try:
                cursor = 0
                redis_keys: List[str] = []
                while True:
                    cursor, keys = await self._redis_client.scan(cursor=cursor, match=pattern, count=100)
                    redis_keys.extend(keys)
                    if cursor == 0:
                        break
                if redis_keys:
                    res = await self._redis_client.delete(*redis_keys)
                    deleted_count += res
            except Exception as e:
                logger.warning(f"Redis scan/delete pattern failed for pattern '{pattern}': {e}.")
                self._is_redis_available = False

        return deleted_count

    async def clear(self) -> bool:
        """Clears all entries from memory cache and Redis (FLUSHDB)."""
        self._memory_cache.clear()
        if self._is_redis_available and self._redis_client:
            try:
                await self._redis_client.flushdb()
                return True
            except Exception as e:
                logger.warning(f"Redis FLUSHDB failed: {e}.")
                self._is_redis_available = False
                return False
        return True

    async def close(self) -> None:
        """Closes the Redis client connection pool."""
        if self._redis_client:
            try:
                await self._redis_client.aclose()
                logger.info("Closed Redis connection pool.")
            except Exception as e:
                logger.warning(f"Error closing Redis connection pool: {e}")
            finally:
                self._is_redis_available = False
                self._redis_client = None

    def get_stats(self) -> Dict[str, Any]:
        """Returns statistical telemetry on cache usage and connection status."""
        now = time.time()
        active_memory_keys = [
            k for k, (_, expire_at) in self._memory_cache.items()
            if expire_at is None or expire_at > now
        ]
        total_requests = self._hits + self._misses
        hit_rate = round(self._hits / total_requests, 4) if total_requests > 0 else 0.0

        return {
            "backend": "redis" if self._is_redis_available else "memory",
            "redis_available": self._is_redis_available,
            "redis_url": self.redis_url,
            "active_memory_keys": len(active_memory_keys),
            "hits": self._hits,
            "misses": self._misses,
            "hit_rate": hit_rate,
        }


# Global cache instance for convenient application-wide import
cache = RedisCacheManager()
