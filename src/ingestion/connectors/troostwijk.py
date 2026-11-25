import logging
import re
from typing import List, Optional
from urllib.parse import urljoin
import httpx
from selectolax.lexbor import LexborHTMLParser as HTMLParser
from src.ingestion.base_client import BaseAuctionClient
from src.core.models import RawAuction
from src.utils.http_client import get_async_client, build_url, is_shared_client

logger = logging.getLogger(__name__)

class TroostwijkClient(BaseAuctionClient):
    """Client for ingesting European industrial & commercial auctions from Troostwijk Auctions."""

    BASE_URL = "https://www.troostwijkauctions.com"

    def __init__(self, timeout: int = 30, client: Optional[httpx.AsyncClient] = None):
        self.timeout = timeout
        self.is_external_client = client is not None
        self.client = client or get_async_client(timeout=float(timeout))

    @property
    def portal_id(self) -> str:
        return "troostwijk"

    async def fetch_active_auctions(self) -> List[RawAuction]:
        """Fetches active tangible lot listings from Troostwijk Auctions."""
        logger.info("Fetching active auctions from Troostwijk Auctions...")
        auctions: List[RawAuction] = []
        try:
            url = build_url("/en/auctions", self.BASE_URL, self.client)
            response = await self.client.get(url)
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
        seen_ids = set()

        # Prefer individual auction card anchors (/en/a/..., /es/a/...); fallback to legacy card containers for unit tests
        cards = tree.css("a[href*='/en/a/'], a[href*='/es/a/']")
        if not cards:
            cards = tree.css(".auction-card") or tree.css(".lot-card") or tree.css("div[class*='auctionCard']") or tree.css("div[class*='lot']")

        for idx, card in enumerate(cards, 1):
            try:
                if card.tag == "a":
                    href = card.attributes.get("href", "")
                    raw_text = re.sub(r"\s+", " ", card.text(strip=True)).strip()
                    # Strip leading glued lot count (e.g. '641Bankruptcy...' -> 'Bankruptcy...')
                    title = re.sub(r"^\d+(?=[A-Za-zÁÉÍÓÚÑ])", "", raw_text).strip()
                    location_node = card.css_first(".location, .country")
                    location = location_node.text(strip=True) if location_node else "Europa"
                    if not location_node:
                        loc_match = re.search(r"([A-Z][A-Za-zÀ-ÿ\s().\d-]{1,30},\s*[A-Z]{2})$", title)
                        if loc_match:
                            loc_text = loc_match.group(1).strip()
                            # Handle glued lowercase-to-Capital city boundary (e.g. '...lineNovi Senkovac, HR')
                            glued = re.search(r"[a-z]([A-Z][A-Za-zÀ-ÿ\s().\d-]+,\s*[A-Z]{2})$", loc_text)
                            if glued:
                                loc_text = glued.group(1).strip()
                            location = loc_text
                            title = title[: len(title) - len(loc_text)].strip()
                    description = title
                    starting_bid = 0.0
                else:
                    title_node = card.css_first("h2, h3, .auction-title, a[class*='title']")
                    if not title_node:
                        continue
                    title = title_node.text(strip=True)
                    link_node = card.css_first("a[href]")
                    href = link_node.attributes.get("href", "") if link_node else ""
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

                if not title or len(title) < 4:
                    continue

                lower_title = title.lower()
                if any(kw in lower_title for kw in ["piso", "vivienda", "real estate", "property", "building", "terreno"]):
                    continue

                full_url = urljoin(self.BASE_URL, href)
                source_id = f"TROOSTWIJK-{href.rstrip('/').split('/')[-1]}" if href else f"TROOSTWIJK-{idx}"
                if source_id in seen_ids:
                    continue
                seen_ids.add(source_id)

                raw_auction = RawAuction(
                    portal_id=self.portal_id,
                    source_auction_id=source_id,
                    url=full_url,
                    title=title,
                    description=description,
                    category_hint="Industrial/Liquidation",
                    end_date=None,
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
        if not self.is_external_client and not is_shared_client(self.client):
            await self.client.aclose()
