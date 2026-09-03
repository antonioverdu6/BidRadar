from abc import ABC, abstractmethod
from typing import List, Dict, Any, Optional
from httpx import AsyncClient
from src.utils.http_client import get_async_client

class BaseGlobalClient(ABC):
    """Abstract base class for international auction scrapers (Germany, France, US, EU)."""

    def __init__(self, client: Optional[AsyncClient] = None, country_code: str = "EU"):
        self.client = client or get_async_client()
        self.country_code = country_code

    @property
    @abstractmethod
    def portal_id(self) -> str:
        """Unique portal identifier."""
        pass

    @property
    @abstractmethod
    def portal_name(self) -> str:
        """Human-readable portal name."""
        pass

    @abstractmethod
    async def fetch_active_auctions(self) -> List[Dict[str, Any]]:
        """Fetches active auction items from international endpoint."""
        pass
