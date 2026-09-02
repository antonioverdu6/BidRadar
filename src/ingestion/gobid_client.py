import logging
from typing import List, Optional
import httpx
from selectolax.parser import HTMLParser
from datetime import datetime
from src.ingestion.base_client import BaseAuctionClient
from src.core.models import RawAuction
from src.utils.http_client import get_async_client

logger = logging.getLogger(__name__)

class GobidClient(BaseAuctionClient):
    """Client for ingesting industrial & liquidation auctions from Gobid España (gobid.es)."""

    BASE_URL = "https://www.gobid.es"

    def __init__(self, timeout: int = 30, client: Optional[httpx.AsyncClient] = None):
        self.timeout = timeout
        self.is_external_client = client is not None
        self.client = client or get_async_client(timeout=float(timeout))

    @property
    def portal_id(self) -> str:
        return "gobid"

    async def fetch_active_auctions(self) -> List[RawAuction]:
        """Fetches and parses active tangible auction listings from Gobid España."""
        logger.info("Fetching active auctions from Gobid España...")
        auctions: List[RawAuction] = []
        try:
            url = f"{self.BASE_URL}/es/subastas-bienes-muebles" if not self.client.base_url else "/es/subastas-bienes-muebles"
            response = await self.client.get(url)
            response.raise_for_status()
            auctions = self.parse_auction_list(response.text)
            logger.info(f"Successfully fetched {len(auctions)} active auctions from Gobid España.")
        except httpx.HTTPError as e:
            logger.error(f"Error fetching auctions from Gobid España: {e}")
        except Exception as e:
            logger.error(f"Unexpected error during Gobid ingestion: {e}")
        return auctions

    def parse_auction_list(self, html: str) -> List[RawAuction]:
        """Parses HTML listing page from Gobid into normalized RawAuction records."""
        tree = HTMLParser(html)
        results: List[RawAuction] = []

        cards = tree.css(".auction-item, .lot-item, .card, div[class*='auction-card']")
        if not cards:
            cards = tree.css("a[href*='/subastas/'], a[href*='/lotes/']")

        for card in cards:
            try:
                title_node = card.css_first(".title, .auction-title, h2, h3, .card-title") or card
                link_node = card.css_first("a") if card.tag != "a" else card
                
                href = link_node.attributes.get("href", "") if link_node else ""
                if not href or href == "#":
                    continue

                full_url = href if href.startswith("http") else f"{self.BASE_URL}{href}"
                source_id = href.rstrip("/").split("/")[-1]

                title = title_node.text(strip=True) if title_node else "Subasta Gobid"
                
                lower_title = title.lower()
                if any(kw in lower_title for kw in ["piso", "vivienda", "finca", "terreno", "local", "nave"]):
                    continue

                price_node = card.css_first(".price, .precio, .bid-amount, span[class*='price']")
                starting_bid = 0.0
                if price_node:
                    price_text = price_node.text(strip=True).replace(".", "").replace(",", ".").replace("€", "").strip()
                    try:
                        starting_bid = float(''.join(c for c in price_text if c.isdigit() or c == '.'))
                    except ValueError:
                        starting_bid = 0.0

                location_node = card.css_first(".location, .provincia")
                location = location_node.text(strip=True) if location_node else "España"

                raw_auction = RawAuction(
                    portal_id=self.portal_id,
                    source_auction_id=source_id,
                    url=full_url,
                    title=title,
                    description=title,
                    category_hint="Industrial/Concursal",
                    end_date=datetime.now(),
                    starting_bid=starting_bid,
                    location=location,
                    raw_payload={"title": title, "url": full_url}
                )
                results.append(raw_auction)
            except Exception as e:
                logger.warning(f"Error parsing Gobid card: {e}")
                continue

        return results

    async def close(self) -> None:
        if not self.is_external_client:
            await self.client.aclose()
