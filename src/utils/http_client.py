import logging
import re
from typing import Optional
import httpx

logger = logging.getLogger(__name__)

TGSS_SEARCH_URL = "https://w6.seg-social.es/subastas/SubaSeControladorInter?opcion=6&avanzada=1"
TGSS_GUIDED_SEARCH_URL = "https://w6.seg-social.es/subastas/SubaSeControladorInter?opcion=2"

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

def is_tgss_auction(url: str, portal_id: Optional[str] = None) -> bool:
    """Returns True if the auction belongs to the TGSS Seguridad Social portal."""
    return (portal_id or "").lower() == "tgss" or "seg-social.es" in (url or "").lower()


def resolve_portal_url(url: str, portal_id: Optional[str] = None) -> str:
    """Normalizes and repairs portal URLs so user-facing links open valid, accessible pages."""
    clean_url = (url or "").replace("boe.es.", "boe.es").replace("/./", "/")
    pid = (portal_id or "").lower()

    if pid == "trademat" or "subastastrademat.com" in clean_url.lower():
        clean_url = clean_url.replace("/subasta/", "/producto/")

    if pid == "pnsd" or "pnsd.sanidad.gob.es" in clean_url.lower():
        clean_url = re.sub(r"(https?://pnsd\.sanidad\.gob\.es)(?:\.\./)+", r"\1/", clean_url, flags=re.IGNORECASE)

    if is_tgss_auction(clean_url, pid):
        lower_url = clean_url.lower()
        if (
            "opcion=13" in lower_url
            or "opcion=8" in lower_url
            or "opcion=5" in lower_url
            or "subasecontroladorinter" not in lower_url
        ):
            return TGSS_SEARCH_URL

    return clean_url


def is_shared_client(client: Optional[httpx.AsyncClient]) -> bool:
    """Returns True if the given client is the module-level shared pool instance."""
    return client is not None and client is _shared_client


async def close_shared_client() -> None:
    """Closes the shared HTTP connection pool session if active."""
    global _shared_client
    if _shared_client is not None and not _shared_client.is_closed:
        await _shared_client.aclose()
        _shared_client = None
        logger.info("Closed shared HTTP connection pool session.")
