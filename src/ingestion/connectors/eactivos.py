import logging
from typing import List, Optional
import httpx
from selectolax.lexbor import LexborHTMLParser as HTMLParser
from src.ingestion.base_client import BaseAuctionClient
from src.core.models import RawAuction
from src.utils.http_client import get_async_client, build_url, is_shared_client

logger = logging.getLogger(__name__)

class EActivosClient(BaseAuctionClient):
    """Client for ingesting active auction listings from e-Activos (e-subastas.es)."""

    BASE_URL = "https://www.eactivos.com"

    def __init__(self, timeout: int = 30, client: Optional[httpx.AsyncClient] = None):
        self.timeout = timeout
        self.is_external_client = client is not None
        self.client = client or get_async_client(timeout=float(timeout))

    @property
    def portal_id(self) -> str:
        return "eactivos"

    async def fetch_active_auctions(self) -> List[RawAuction]:
        """Fetches and parses active tangible auction listings from e-Activos."""
        logger.info("Fetching active auctions from e-Activos...")
        auctions: List[RawAuction] = []
        try:
            url = build_url("/listado-de-lotes", self.BASE_URL, self.client)
            response = await self.client.get(url)
            if response.status_code != 200:
                url = build_url("/listado-de-maquinaria", self.BASE_URL, self.client)
                response = await self.client.get(url)
            
            if response.status_code == 200:
                auctions = self.parse_auction_list(response.text)
            logger.info(f"Successfully fetched {len(auctions)} active auctions from e-Activos.")
        except httpx.HTTPError as e:
            logger.error(f"Error fetching auctions from e-Activos: {e}")
        except Exception as e:
            logger.error(f"Unexpected error during e-Activos ingestion: {e}")
        return auctions

    def parse_auction_list(self, html: str) -> List[RawAuction]:
        """Parses HTML listing page from e-Activos into normalized RawAuction records."""
        tree = HTMLParser(html)
        results: List[RawAuction] = []

        cards = tree.css(".liquidation-card, .subasta-card, .lot-item, .card, div[class*='subasta']")
        if not cards:
            cards = tree.css("a[href*='/lote/'], a[href*='/subasta/'], a[href*='/listado-de-']")

        for card in cards:
            try:
                title_node = card.css_first(".title, .subasta-title, h2, h3, .card-title") or card
                link_node = card.css_first("a") if card.tag != "a" else card
                
                href = link_node.attributes.get("href", "") if link_node else ""
                if not href or href == "#":
                    continue

                full_url = href if href.startswith("http") else f"{self.BASE_URL}{href}"
                source_id = href.rstrip("/").split("/")[-1]

                title = title_node.text(strip=True) if title_node else "Subasta e-Activos"
                
                lower_title = title.lower()
                if any(kw in lower_title for kw in ["piso", "vivienda", "finca", "terreno", "local", "nave"]):
                    continue

                price_node = card.css_first(".precio, .price, .bid-amount, span[class*='price']")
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
                    category_hint="Concursal",
                    end_date=None,
                    starting_bid=starting_bid,
                    location=location,
                    raw_payload={"title": title, "url": full_url}
                )
                results.append(raw_auction)
            except Exception as e:
                logger.warning(f"Error parsing e-Activos card: {e}")
                continue

        return results

    async def close(self) -> None:
        if not self.is_external_client and not is_shared_client(self.client):
            await self.client.aclose()
