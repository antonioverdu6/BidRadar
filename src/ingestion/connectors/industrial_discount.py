import logging
import re
from typing import List, Optional
from urllib.parse import urljoin
import httpx
from selectolax.lexbor import LexborHTMLParser as HTMLParser
from datetime import datetime
from src.ingestion.base_client import BaseAuctionClient
from src.core.models import RawAuction
from src.utils.http_client import get_async_client, build_url, is_shared_client

logger = logging.getLogger(__name__)

EXCLUDED_KEYWORDS = [
    "piso", "vivienda", "finca", "terreno", "local", "nave", "edificio",
    "solar", "garaje", "parking", "parcela", "chatarra", "obras de arte",
    "escultura", "cuadro", "pintura", "real estate"
]

VEHICLE_MACHINERY_KEYWORDS = [
    "car", "truck", "van", "excavator", "machinery", "lathe", "t-roc", "bmw",
    "iveco", "volvo", "caterpillar", "forklift", "pump", "cutter", "press",
    "industrial", "tractor", "crane", "scanner"
]

CONSUMER_STOCK_KEYWORDS = [
    "clothing", "shoes", "cosmetics", "furniture", "food", "bottles",
    "stock", "antiques", "book", "stationery", "lighting", "watches"
]

class IndustrialDiscountClient(BaseAuctionClient):
    """Client for ingesting industrial machinery & commercial liquidation auctions from Industrial Discount (industrialdiscount.es)."""

    BASE_URL = "https://www.industrialdiscount.es"

    def __init__(self, timeout: int = 30, client: Optional[httpx.AsyncClient] = None):
        self.timeout = timeout
        self.is_external_client = client is not None
        self.client = client or get_async_client(timeout=float(timeout))

    @property
    def portal_id(self) -> str:
        return "industrial_discount"

    async def fetch_active_auctions(self) -> List[RawAuction]:
        """Fetches and parses active tangible auction listings from Industrial Discount."""
        logger.info("Fetching active auctions from Industrial Discount...")
        auctions: List[RawAuction] = []

        try:
            url = build_url("/stock/", self.BASE_URL, self.client)
            response = await self.client.get(url, follow_redirects=True)
            if response.status_code == 200:
                auctions = self.parse_auction_list(response.text)
                logger.info(f"Successfully fetched {len(auctions)} active auctions from Industrial Discount.")
        except httpx.HTTPError as e:
            logger.error(f"Error fetching auctions from Industrial Discount: {e}")
        except Exception as e:
            logger.error(f"Unexpected error during Industrial Discount ingestion: {e}")

        return auctions

    def parse_auction_list(self, html: str) -> List[RawAuction]:
        """Parses HTML listing page from Industrial Discount into normalized RawAuction records with strict heuristic filtering."""
        tree = HTMLParser(html)
        results: List[RawAuction] = []
        seen_urls = set()

        links = tree.css("a[href]")
        for idx, link in enumerate(links, 1):
            try:
                href = link.attributes.get("href", "")
                if not href or href in seen_urls:
                    continue

                if "/auctions/" not in href and "/lots/" not in href and "/subasta" not in href:
                    continue

                if "livechat" in href or "javascript" in href or "tel:" in href:
                    continue

                seen_urls.add(href)
                full_url = urljoin(self.BASE_URL, href)
                source_id = href.rstrip("/").split("/")[-1] or f"ind-disc-{idx}"

                # Extract title from link text or slug, stripping glued CTA suffixes
                title = re.sub(r"\s+", " ", link.text(strip=True)).strip()
                title = re.sub(r"(?:Learn(?:\s+more)?|Ver\s+m[aá]s)\s*$", "", title, flags=re.IGNORECASE).strip()
                if not title or len(title) < 4:
                    slug = href.rstrip("/").split("/")[-1]
                    title = slug.replace("-", " ").capitalize()

                lower_title = title.lower()
                # Strict noise & real estate heuristic exclusion
                if any(kw in lower_title for kw in EXCLUDED_KEYWORDS):
                    continue

                # Category classification
                if any(kw in lower_title for kw in VEHICLE_MACHINERY_KEYWORDS):
                    category_hint = "Vehicles & Heavy Industrial Equipment"
                elif any(kw in lower_title for kw in CONSUMER_STOCK_KEYWORDS):
                    category_hint = "Commercial Stock & Consumer Goods"
                else:
                    category_hint = "Industrial Liquidation"

                raw_auction = RawAuction(
                    portal_id=self.portal_id,
                    source_auction_id=source_id,
                    url=full_url,
                    title=title,
                    description=title,
                    category_hint=category_hint,
                    end_date=datetime.now(),
                    starting_bid=0.0,
                    location="España / UE",
                    raw_payload={"title": title, "url": full_url}
                )
                results.append(raw_auction)
            except Exception as e:
                logger.warning(f"Error parsing Industrial Discount item: {e}")
                continue

        return results

    async def close(self) -> None:
        if not self.is_external_client and not is_shared_client(self.client):
            await self.client.aclose()
