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
    "escultura", "cuadro", "pintura"
]

VEHICLE_MACHINERY_KEYWORDS = [
    "tractor", "camion", "truck", "carretilla", "excavadora", "grua",
    "remolque", "furgo", "volkswagen", "audi", "bmw", "iveco", "caterpillar",
    "massey ferguson", "forklift", "lathe", "torno", "cnc", "prensa"
]

IT_ELECTRONICS_KEYWORDS = [
    "ordenador", "laptop", "pc", "servidor", "impresora", "scanner",
    "pantalla", "robot", "transcranial", "elastography", "medical"
]

class SurplexClient(BaseAuctionClient):
    """Client for ingesting industrial machinery & B2B liquidation auctions from Surplex (surplex.com)."""

    BASE_URL = "https://www.surplex.com"

    def __init__(self, timeout: int = 30, client: Optional[httpx.AsyncClient] = None):
        self.timeout = timeout
        self.is_external_client = client is not None
        self.client = client or get_async_client(timeout=float(timeout))

    @property
    def portal_id(self) -> str:
        return "surplex"

    async def fetch_active_auctions(self) -> List[RawAuction]:
        """Fetches and parses active tangible auction listings from Surplex."""
        logger.info("Fetching active auctions from Surplex...")
        auctions: List[RawAuction] = []

        try:
            url = build_url("/es/subastas.html", self.BASE_URL, self.client)
            response = await self.client.get(url, follow_redirects=True)
            if response.status_code == 200:
                auctions = self.parse_auction_list(response.text)
                logger.info(f"Successfully fetched {len(auctions)} active auctions from Surplex.")
        except httpx.HTTPError as e:
            logger.error(f"Error fetching auctions from Surplex: {e}")
        except Exception as e:
            logger.error(f"Unexpected error during Surplex ingestion: {e}")

        return auctions

    def parse_auction_list(self, html: str) -> List[RawAuction]:
        """Parses HTML listing page from Surplex into normalized RawAuction records with strict heuristic filtering."""
        tree = HTMLParser(html)
        results: List[RawAuction] = []
        seen_urls = set()

        links = tree.css("a[href]")
        for idx, link in enumerate(links, 1):
            try:
                href = link.attributes.get("href", "")
                if not href or href in seen_urls:
                    continue

                if "/a/" not in href and "/subasta/" not in href:
                    continue

                if href.endswith("/es/subastas.html") or "cookie" in href.lower():
                    continue

                seen_urls.add(href)
                full_url = urljoin(self.BASE_URL, href)
                source_id = href.rstrip("/").split("/")[-1] or f"surplex-{idx}"

                raw_title = re.sub(r"\s+", " ", link.text(strip=True)).strip()
                # Strip glued lot count badge (e.g. '211Professional film...' -> 'Professional film...')
                title = re.sub(r"^\d+(?=[A-Za-zÁÉÍÓÚÑ])", "", raw_title).strip()
                if not title or len(title) < 4 or title.lower() in ["view all auctions", "ver más", "ver todas"]:
                    continue

                lower_title = title.lower()
                # Strict noise & real estate heuristic exclusion
                if any(kw in lower_title for kw in EXCLUDED_KEYWORDS):
                    continue

                # Category classification
                if any(kw in lower_title for kw in VEHICLE_MACHINERY_KEYWORDS):
                    category_hint = "Vehicles & Heavy Equipment"
                elif any(kw in lower_title for kw in IT_ELECTRONICS_KEYWORDS):
                    category_hint = "IT & Electronics"
                else:
                    category_hint = "Industrial Machinery & Equipment"

                raw_auction = RawAuction(
                    portal_id=self.portal_id,
                    source_auction_id=source_id,
                    url=full_url,
                    title=title,
                    description=title,
                    category_hint=category_hint,
                    end_date=datetime.now(),
                    starting_bid=0.0,
                    location="Europa",
                    raw_payload={"title": title, "url": full_url}
                )
                results.append(raw_auction)
            except Exception as e:
                logger.warning(f"Error parsing Surplex link item: {e}")
                continue

        return results

    async def close(self) -> None:
        if not self.is_external_client and not is_shared_client(self.client):
            await self.client.aclose()
