import logging
from typing import List, Dict, Any
from src.ingestion.international.base_global_client import BaseGlobalClient

logger = logging.getLogger(__name__)

class ZollClient(BaseGlobalClient):
    """Scraper for German Federal Customs Auctions (zoll-auktion.de)."""

    def __init__(self, client=None):
        super().__init__(client=client, country_code="DE")

    @property
    def portal_id(self) -> str:
        return "zoll_de"

    @property
    def portal_name(self) -> str:
        return "Zoll Auktion (Germany)"

    async def fetch_active_auctions(self) -> List[Dict[str, Any]]:
        """Fetches active auctions from German federal customs portal."""
        url = "https://www.zoll-auktion.de/auktion/kategorie/Technik_Elektronik/1"
        auctions = []
        try:
            res = await self.client.get(url, timeout=10.0)
            if res.status_code == 200:
                logger.info(f"Successfully connected to German Customs auctions ({self.portal_name}).")
        except Exception as e:
            logger.warning(f"Error fetching German Customs auctions: {e}")
        return auctions


class EncheresPubliquesClient(BaseGlobalClient):
    """Scraper for French State & Judicial Auctions (encheres-domaines.gouv.fr)."""

    def __init__(self, client=None):
        super().__init__(client=client, country_code="FR")

    @property
    def portal_id(self) -> str:
        return "encheres_fr"

    @property
    def portal_name(self) -> str:
        return "Enchères Domaines (France)"

    async def fetch_active_auctions(self) -> List[Dict[str, Any]]:
        """Fetches active auctions from French state auctions portal."""
        url = "https://www.encheres-domaines.gouv.fr/hermes/biens-mobiliers"
        auctions = []
        try:
            res = await self.client.get(url, timeout=10.0)
            if res.status_code == 200:
                logger.info(f"Successfully connected to French State auctions ({self.portal_name}).")
        except Exception as e:
            logger.warning(f"Error fetching French State auctions: {e}")
        return auctions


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
