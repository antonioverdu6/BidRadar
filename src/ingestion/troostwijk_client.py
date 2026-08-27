import logging
from typing import List, Optional
import httpx
from selectolax.parser import HTMLParser
from datetime import datetime
from src.ingestion.base_client import BaseAuctionClient
from src.core.models import RawAuction

logger = logging.getLogger(__name__)

class TroostwijkClient(BaseAuctionClient):
    """Client for ingesting European industrial & commercial auctions from Troostwijk Auctions."""

    BASE_URL = "https://www.troostwijkauctions.com"

    def __init__(self, timeout: int = 30):
        self.timeout = timeout
        self.client = httpx.AsyncClient(
            base_url=self.BASE_URL,
            timeout=self.timeout,
            follow_redirects=True,
            headers={
                "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
                "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
                "Accept-Language": "es-ES,es;q=0.9,en;q=0.8"
            }
        )

    @property
    def portal_id(self) -> str:
        return "troostwijk"

    async def fetch_active_auctions(self) -> List[RawAuction]:
        """Fetches active tangible lot listings from Troostwijk Auctions."""
        logger.info("Fetching active auctions from Troostwijk Auctions...")
        auctions: List[RawAuction] = []
        try:
            # Active auctions list page for Spain / Europe
            response = await self.client.get("/es/subastas")
            if response.status_code != 200:
                response = await self.client.get("/en/auctions")
                
            if response.status_code == 200:
                html = response.text
                auctions = self.parse_auction_list(html)
            logger.info(f"Successfully fetched {len(auctions)} active auctions from Troostwijk Auctions.")
        except httpx.HTTPError as e:
            logger.error(f"Error fetching auctions from Troostwijk Auctions: {e}")
        except Exception as e:
            logger.error(f"Unexpected error during Troostwijk Auctions ingestion: {e}")
        return auctions

    def parse_auction_list(self, html: str) -> List[RawAuction]:
        """Parses Troostwijk Auctions HTML results into normalized RawAuction records."""
        tree = HTMLParser(html)
        results: List[RawAuction] = []

        cards = tree.css(".auction-card") or tree.css(".lot-card") or tree.css("article") or tree.css("div[class*='auctionCard']") or tree.css("div[class*='lot']")
        for idx, card in enumerate(cards, 1):
            try:
                title_node = card.css_first("h2, h3, .auction-title, a[class*='title']")
                if not title_node:
                    continue

                title = title_node.text(strip=True)
                lower_title = title.lower()

                # Filter out real estate assets
                if any(kw in lower_title for kw in ["piso", "vivienda", "real estate", "property", "building", "terreno"]):
                    continue

                link_node = card.css_first("a[href]")
                href = link_node.attributes.get("href", "") if link_node else ""
                full_url = href if href.startswith("http") else f"{self.BASE_URL}{href}"

                source_id = f"TROOSTWIJK-{idx}"
                if href:
                    source_id = f"TROOSTWIJK-{href.rstrip('/').split('/')[-1]}"

                desc_node = card.css_first(".description, p, .subtitle")
                description = desc_node.text(strip=True) if desc_node else title

                price_node = card.css_first(".price, .bid, span[class*='price']")
                starting_bid = 0.0
                if price_node:
                    price_text = price_node.text(strip=True).replace(".", "").replace(",", ".").replace("€", "").strip()
                    try:
                        starting_bid = float(''.join(c for c in price_text if c.isdigit() or c == '.'))
                    except ValueError:
                        starting_bid = 0.0

                location_node = card.css_first(".location, .country")
                location = location_node.text(strip=True) if location_node else "España / UE"

                raw_auction = RawAuction(
                    portal_id=self.portal_id,
                    source_auction_id=source_id,
                    url=full_url,
                    title=title,
                    description=description,
                    category_hint="Industrial/Liquidation",
                    end_date=datetime.now(),
                    starting_bid=starting_bid,
                    location=location,
                    raw_payload={"title": title, "url": full_url}
                )
                results.append(raw_auction)
            except Exception as e:
                logger.warning(f"Error parsing Troostwijk card: {e}")
                continue

        return results

    async def close(self) -> None:
        await self.client.aclose()
