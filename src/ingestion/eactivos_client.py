import logging
from typing import List, Optional
import httpx
from selectolax.parser import HTMLParser
from datetime import datetime
from src.ingestion.base_client import BaseAuctionClient
from src.core.models import RawAuction
from src.utils.http_client import get_async_client

logger = logging.getLogger(__name__)

class EActivosClient(BaseAuctionClient):
    """Client for ingesting liquidation & bankruptcy auctions from e-Activos (eactivos.com)."""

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
        logger.info("Fetching active liquidation auctions from e-Activos...")
        auctions: List[RawAuction] = []
        try:
            url = f"{self.BASE_URL}/listado-de-lotes" if not self.client.base_url else "/listado-de-lotes"
            response = await self.client.get(url)
            response.raise_for_status()
            html = response.text
            auctions = self.parse_auction_list(html)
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
        
        cards = tree.css(".card-subasta, .item-subasta, .subasta-box, article.subasta")
        if not cards:
            cards = tree.css("div[class*='subasta'], div[class*='auction']")

        for card in cards:
            try:
                title_node = card.css_first("h2, h3, .title, .subasta-titulo, a[class*='title']")
                link_node = card.css_first("a[href*='/subasta/'], a[href*='/lote/']") or title_node
                
                if not link_node:
                    continue

                href = link_node.attributes.get("href", "")
                full_url = href if href.startswith("http") else f"{self.BASE_URL}{href}"
                
                source_id = href.rstrip("/").split("/")[-1] if href else f"eactivos_{len(results)+1}"
                title = title_node.text(strip=True) if title_node else "Subasta e-Activos"
                
                lower_title = title.lower()
                if any(kw in lower_title for kw in ["piso", "chalet", "terreno", "finca", "local comercial", "garaje", "nave industrial", "vivienda"]):
                    continue

                desc_node = card.css_first(".description, .subasta-desc, p")
                description = desc_node.text(strip=True) if desc_node else ""

                price_node = card.css_first(".price, .precio, .puja-actual, span[class*='price']")
                starting_bid = 0.0
                if price_node:
                    price_text = price_node.text(strip=True).replace(".", "").replace(",", ".").replace("€", "").strip()
                    try:
                        starting_bid = float(''.join(c for c in price_text if c.isdigit() or c == '.'))
                    except ValueError:
                        starting_bid = 0.0

                location_node = card.css_first(".location, .provincia, .subasta-ubicacion")
                location = location_node.text(strip=True) if location_node else "España"

                raw_auction = RawAuction(
                    portal_id=self.portal_id,
                    source_auction_id=source_id,
                    url=full_url,
                    title=title,
                    description=description,
                    category_hint="Liquidation/Concursal",
                    end_date=datetime.now(),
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
        if not self.is_external_client:
            await self.client.aclose()
