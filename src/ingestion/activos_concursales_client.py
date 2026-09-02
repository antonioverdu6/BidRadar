import logging
from typing import List, Optional
import httpx
from selectolax.parser import HTMLParser
from datetime import datetime
from src.ingestion.base_client import BaseAuctionClient
from src.core.models import RawAuction
from src.utils.http_client import get_async_client

logger = logging.getLogger(__name__)

class ActivosConcursalesClient(BaseAuctionClient):
    """Client for ingesting bankruptcy & corporate liquidation auctions from Activos Concursales (activosconcursales.com)."""

    BASE_URL = "https://www.activosconcursales.com"

    def __init__(self, timeout: int = 30, client: Optional[httpx.AsyncClient] = None):
        self.timeout = timeout
        self.is_external_client = client is not None
        self.client = client or get_async_client(timeout=float(timeout))

    @property
    def portal_id(self) -> str:
        return "activos_concursales"

    async def fetch_active_auctions(self) -> List[RawAuction]:
        """Fetches active tangible movable auctions from Activos Concursales."""
        logger.info("Fetching active liquidation auctions from Activos Concursales...")
        auctions: List[RawAuction] = []
        try:
            url = f"{self.BASE_URL}/subastas" if not self.client.base_url else "/subastas"
            response = await self.client.get(url)
            if response.status_code != 200:
                url = f"{self.BASE_URL}/listado-subastas" if not self.client.base_url else "/listado-subastas"
                response = await self.client.get(url)
            
            if response.status_code == 200:
                auctions = self.parse_auction_list(response.text)
            logger.info(f"Successfully fetched {len(auctions)} active auctions from Activos Concursales.")
        except httpx.HTTPError as e:
            logger.error(f"Error fetching auctions from Activos Concursales: {e}")
        except Exception as e:
            logger.error(f"Unexpected error during Activos Concursales ingestion: {e}")
        return auctions

    def parse_auction_list(self, html: str) -> List[RawAuction]:
        """Parses HTML listing page from Activos Concursales into RawAuction records."""
        tree = HTMLParser(html)
        results: List[RawAuction] = []

        cards = tree.css(".card-subasta, .subasta-item, .item-lote, article, div[class*='subasta']")
        if not cards:
            cards = tree.css("a[href*='/subasta/'], a[href*='/lote/']")

        seen_cards = set()
        unique_cards = []
        for c in cards:
            if c not in seen_cards:
                seen_cards.add(c)
                unique_cards.append(c)

        for idx, card in enumerate(unique_cards, 1):
            try:
                title_node = card.css_first("h2, h3, .title, .titulo, a[class*='title']")
                if not title_node:
                    title_node = card.css_first("a") or card
                
                title = title_node.text(strip=True) if title_node else "Subasta Activos Concursales"
                lower_title = title.lower()

                # Filter out real estate assets
                if any(kw in lower_title for kw in ["piso", "vivienda", "finca", "terreno", "local", "garaje", "nave", "chalet", "parcela"]):
                    continue

                link_node = card.css_first("a[href]") if card.tag != "a" else card
                href = link_node.attributes.get("href", "") if link_node else ""
                full_url = href if href.startswith("http") else f"{self.BASE_URL}{href}"

                raw_id = href.rstrip("/").split("/")[-1] if href else f"{idx}"
                source_id = raw_id if raw_id.startswith("ACTIVOSCONCURSALES") else f"ACTIVOSCONCURSALES-{raw_id}"

                desc_node = card.css_first(".descripcion, .description, p")
                description = desc_node.text(strip=True) if desc_node else title

                price_node = card.css_first(".price, .precio, .valoracion, span[class*='price']")
                starting_bid = 0.0
                if price_node:
                    price_text = price_node.text(strip=True).replace(".", "").replace(",", ".").replace("€", "").strip()
                    try:
                        starting_bid = float(''.join(c for c in price_text if c.isdigit() or c == '.'))
                    except ValueError:
                        starting_bid = 0.0

                location_node = card.css_first(".location, .provincia, .ubicacion")
                location = location_node.text(strip=True) if location_node else "España"

                raw_auction = RawAuction(
                    portal_id=self.portal_id,
                    source_auction_id=source_id,
                    url=full_url,
                    title=title,
                    description=description,
                    category_hint="Activos Concursales",
                    end_date=datetime.now(),
                    starting_bid=starting_bid,
                    location=location,
                    raw_payload={"title": title, "url": full_url}
                )
                results.append(raw_auction)
            except Exception as e:
                logger.warning(f"Error parsing Activos Concursales item: {e}")
                continue

        return results

    async def close(self) -> None:
        if not self.is_external_client:
            await self.client.aclose()
