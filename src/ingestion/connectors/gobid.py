import logging
from typing import List, Optional
from urllib.parse import urljoin
import httpx
from selectolax.lexbor import LexborHTMLParser as HTMLParser
from src.ingestion.base_client import BaseAuctionClient
from src.core.models import RawAuction
from src.utils.http_client import get_async_client, build_url, is_shared_client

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
        """Fetches and parses active tangible auction listings from Gobid España bypassing Cloudflare WAF."""
        logger.info("Fetching active auctions from Gobid España...")
        auctions: List[RawAuction] = []

        # 1. Attempt Cloudflare WAF bypass using curl_cffi Chrome impersonation
        try:
            from curl_cffi import requests as cffi_requests
            response_cffi = cffi_requests.get(
                f"{self.BASE_URL}/es/subastas",
                impersonate="chrome120",
                timeout=self.timeout,
                headers={"Accept-Language": "es-ES,es;q=0.9"}
            )
            if response_cffi.status_code == 200:
                auctions = self.parse_auction_list(response_cffi.text)
                logger.info(f"Successfully fetched {len(auctions)} active auctions from Gobid España via WAF bypass.")
                return auctions
        except Exception as e:
            logger.warning(f"curl_cffi WAF bypass attempt for Gobid failed: {e}. Falling back to httpx.")

        # 2. Standard httpx fallback
        try:
            url = build_url("/es/subastas", self.BASE_URL, self.client)
            response = await self.client.get(url)
            if response.status_code == 200:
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

        cards = tree.css(".auction-item, .lot-item, .card, div[class*='auction-card'], div[class*='asteCard']")
        if not cards:
            cards = tree.css("a[href*='/subastas/'], a[href*='/lotes/']")

        for idx, card in enumerate(cards, 1):
            try:
                title_node = card.css_first(".title, .auction-title, h2, h3, .card-title") or card
                link_node = card.css_first("a") if card.tag != "a" else card
                
                href = link_node.attributes.get("href", "") if link_node else ""
                clean_href = href.rstrip("/")
                if (
                    not href
                    or href == "#"
                    or "/categorias/" in href.lower()
                    or clean_href.endswith(("/subastas", "/aste", "/auctions", "/subhastes", "/categorias"))
                ):
                    continue

                full_url = urljoin(self.BASE_URL, href)
                source_id = href.rstrip("/").split("/")[-1] or f"{idx}"

                title = title_node.text(strip=True) if title_node else "Subasta Gobid"
                if not title or title.lower() in {
                    "subastas", "todas las subastas", "categorías", "todas las categorias",
                    "ver mas", "ver más", "español", "english", "italiano", "català",
                    "македонски", "русский"
                }:
                    continue
                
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
                    end_date=None,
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
        if not self.is_external_client and not is_shared_client(self.client):
            await self.client.aclose()
