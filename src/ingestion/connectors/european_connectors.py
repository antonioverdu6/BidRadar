import logging
from typing import List, Dict, Any, Optional
from selectolax.lexbor import LexborHTMLParser
from src.ingestion.international.base_global_client import BaseGlobalClient

logger = logging.getLogger(__name__)

class ZollParser:
    """HTML Parser for German Federal Customs Auctions (zoll-auktion.de)."""

    @staticmethod
    def parse_auction_list(html_content: str) -> List[Dict[str, Any]]:
        results = []
        if not html_content:
            return results
        parser = LexborHTMLParser(html_content)
        for item_node in parser.css("div.artikel, div.item, tr.row"):
            title_node = item_node.css_first("a.title, a.heading, .titel a")
            price_node = item_node.css_first(".betrag, .preis, .price")
            if title_node:
                title = title_node.text(strip=True)
                href = title_node.attributes.get("href", "")
                price_str = price_node.text(strip=True) if price_node else "0"
                
                results.append({
                    "title": title,
                    "url": f"https://www.zoll-auktion.de{href}" if href.startswith("/") else href,
                    "starting_bid": float(price_str.replace("€", "").replace(".", "").replace(",", ".").strip()) if price_str else 0.0,
                    "country": "DE"
                })
        return results


class EncheresParser:
    """HTML Parser for French State & Judicial Auctions (encheres-domaines.gouv.fr)."""

    @staticmethod
    def parse_auction_list(html_content: str) -> List[Dict[str, Any]]:
        results = []
        if not html_content:
            return results
        parser = LexborHTMLParser(html_content)
        for item_node in parser.css("div.fiche-bien, div.card, tr.line"):
            title_node = item_node.css_first("h2.title, a.title-link, .libelle a")
            price_node = item_node.css_first(".mise-a-prix, .prix, .price")
            if title_node:
                title = title_node.text(strip=True)
                href = title_node.attributes.get("href", "")
                price_str = price_node.text(strip=True) if price_node else "0"

                results.append({
                    "title": title,
                    "url": f"https://www.encheres-domaines.gouv.fr{href}" if href.startswith("/") else href,
                    "starting_bid": float(price_str.replace("€", "").replace(" ", "").replace(",", ".").strip()) if price_str else 0.0,
                    "country": "FR"
                })
        return results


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
                auctions = ZollParser.parse_auction_list(res.text)
                logger.info(f"Successfully fetched {len(auctions)} German Customs auctions ({self.portal_name}).")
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
                auctions = EncheresParser.parse_auction_list(res.text)
                logger.info(f"Successfully fetched {len(auctions)} French State auctions ({self.portal_name}).")
        except Exception as e:
            logger.warning(f"Error fetching French State auctions: {e}")
        return auctions
