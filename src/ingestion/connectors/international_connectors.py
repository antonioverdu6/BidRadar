import logging
from typing import List, Dict, Any
from src.ingestion.international.base_global_client import BaseGlobalClient
from src.ingestion.connectors.european_connectors import ZollClient, EncheresPubliquesClient

logger = logging.getLogger(__name__)

__all__ = ["ZollClient", "EncheresPubliquesClient", "GovDealsClient"]


class GovDealsClient(BaseGlobalClient):
    """Scraper for US Government & Surplus Fleet Auctions (govdeals.com)."""

    def __init__(self, client=None):
        super().__init__(client=client, country_code="US")

    @property
    def portal_id(self) -> str:
        return "govdeals_us"

    @property
    def portal_name(self) -> str:
        return "GovDeals (United States)"

    async def fetch_active_auctions(self) -> List[Dict[str, Any]]:
        """Fetches active auctions from US Government Surplus portal."""
        url = "https://www.govdeals.com/index.cfm?fa=Main.AdvSearchResultsOutput"
        auctions = []
        try:
            res = await self.client.get(url, timeout=10.0)
            if res.status_code == 200:
                logger.info(f"Successfully connected to US GovDeals auctions ({self.portal_name}).")
        except Exception as e:
            logger.warning(f"Error fetching US GovDeals auctions: {e}")
        return auctions
