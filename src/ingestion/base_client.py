import logging
from abc import ABC, abstractmethod
from typing import List
from src.core.models import RawAuction

logger = logging.getLogger(__name__)

class BaseAuctionClient(ABC):
    """Abstract Base Class for multi-portal auction client implementations."""

    @property
    @abstractmethod
    def portal_id(self) -> str:
        """Returns the unique portal identifier string (e.g., 'boe', 'escrapalia', 'eactivos', 'gobid')."""
        pass

    @abstractmethod
    async def fetch_active_auctions(self) -> List[RawAuction]:
        """Fetches active auction lots from the target portal and returns normalized RawAuction records."""
        pass

    @abstractmethod
    async def close(self) -> None:
        """Closes any open HTTP sessions or underlying connections."""
        pass
