import logging
from typing import Optional
import httpx

logger = logging.getLogger(__name__)

_shared_client: Optional[httpx.AsyncClient] = None

def get_async_client(timeout: float = 30.0) -> httpx.AsyncClient:
    """Returns a shared, high-performance httpx.AsyncClient with connection pooling."""
    global _shared_client
    if _shared_client is None or _shared_client.is_closed:
        limits = httpx.Limits(max_keepalive_connections=20, max_connections=30)
        timeout_config = httpx.Timeout(timeout, connect=10.0)
        headers = {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
        }
        _shared_client = httpx.AsyncClient(
            limits=limits,
            timeout=timeout_config,
            follow_redirects=True,
            headers=headers
        )
        logger.info("Initialized shared HTTP connection pool session.")
    return _shared_client

def build_url(path: str, base_fallback: str, client: Optional[httpx.AsyncClient] = None) -> str:
    """Safely constructs absolute URLs ensuring scheme and domain exist regardless of httpx.AsyncClient base_url configuration."""
    if path.startswith("http://") or path.startswith("https://"):
        return path
    if client and client.base_url and str(client.base_url).strip("/"):
        base = str(client.base_url).rstrip("/")
        return f"{base}/{path.lstrip('/')}"
    return f"{base_fallback.rstrip('/')}/{path.lstrip('/')}"

async def close_shared_client() -> None:
    """Closes the shared HTTP connection pool session if active."""
    global _shared_client
    if _shared_client is not None and not _shared_client.is_closed:
        await _shared_client.aclose()
        _shared_client = None
        logger.info("Closed shared HTTP connection pool session.")
