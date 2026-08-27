import logging
import time
from typing import Any, Dict, Optional
import httpx

logger = logging.getLogger(__name__)

class EscrapaliaClient:
    """Async client for fetching active auction lots directly from Escrapalia's REST API."""

    AUTH_URL = "https://login.escrapalia.com/connect/token"
    API_BASE_URL = "https://api.escrapalia.com"
    WEB_BASE_URL = "https://www.escrapalia.com"

    def __init__(self, timeout: int = 30):
        self.timeout = timeout
        self.access_token: Optional[str] = None
        self.token_expiry: float = 0.0
        self.client = httpx.AsyncClient(
            base_url=self.API_BASE_URL,
            timeout=self.timeout,
            follow_redirects=True,
            headers={
                "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
                "Accept": "application/json, text/plain, */*",
                "Origin": self.WEB_BASE_URL,
                "Referer": f"{self.WEB_BASE_URL}/"
            }
        )

    async def ensure_token(self) -> str:
        """Obtains or refreshes an anonymous public client OAuth token from IdentityServer."""
        now = time.time()
        if self.access_token and now < self.token_expiry - 60:
            return self.access_token

        logger.info("Authenticating with Escrapalia IdentityServer...")
        token_data = {
            "client_id": "escrapalia-web-prd",
            "client_secret": "secret",
            "grant_type": "client_credentials",
            "scope": "web"
        }
        headers = {"Content-Type": "application/x-www-form-urlencoded"}

        async with httpx.AsyncClient(timeout=15) as auth_client:
            response = await auth_client.post(self.AUTH_URL, data=token_data, headers=headers)
            response.raise_for_status()
            payload = response.json()
            self.access_token = payload["access_token"]
            expires_in = payload.get("expires_in", 3600)
            self.token_expiry = now + expires_in
            logger.info("Successfully authenticated with Escrapalia OAuth IdentityServer.")
            return self.access_token

    async def fetch_active_batches(self, page: int = 1, page_size: int = 50) -> Dict[str, Any]:
        """Fetches active auction batches with pagination."""
        token = await self.ensure_token()
        headers = {"Authorization": f"Bearer {token}"}
        params = {
            "page": page,
            "pageSize": page_size
        }
        try:
            response = await self.client.get("/api/web/batch", params=params, headers=headers)
            response.raise_for_status()
            return response.json()
        except httpx.HTTPError as e:
            logger.error(f"Error fetching Escrapalia active batches (page {page}): {e}")
            raise

    async def fetch_batch_detail(self, hash_str: str) -> Dict[str, Any]:
        """Fetches full detailed information for a specific Escrapalia lot hash."""
        token = await self.ensure_token()
        headers = {"Authorization": f"Bearer {token}"}
        params = {"hash": hash_str}
        try:
            response = await self.client.get("/api/web/batch/detail", params=params, headers=headers)
            response.raise_for_status()
            return response.json()
        except httpx.HTTPError as e:
            logger.error(f"Error fetching Escrapalia batch detail for hash '{hash_str}': {e}")
            return {}

    async def close(self):
        """Closes the underlying HTTP client session."""
        await self.client.aclose()
