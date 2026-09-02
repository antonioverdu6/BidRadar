import logging
from typing import List, Optional
import httpx
from selectolax.parser import HTMLParser
from datetime import datetime
from src.ingestion.base_client import BaseAuctionClient
from src.core.models import RawAuction
from src.utils.http_client import get_async_client

logger = logging.getLogger(__name__)

class TgssClient(BaseAuctionClient):
    """Client for ingesting seized movable asset auctions from Seguridad Social (TGSS)."""

    BASE_URL = "https://www.seg-social.es"

    def __init__(self, timeout: int = 30, client: Optional[httpx.AsyncClient] = None):
        self.timeout = timeout
        self.is_external_client = client is not None
        self.client = client or get_async_client(timeout=float(timeout))

    @property
    def portal_id(self) -> str:
        return "tgss"

    async def fetch_active_auctions(self) -> List[RawAuction]:
        """Fetches active tangible movable auctions from Seguridad Social TGSS."""
        logger.info("Fetching active seized asset auctions from TGSS (Seguridad Social)...")
        auctions: List[RawAuction] = []
        try:
            url1 = f"{self.BASE_URL}/wps/portal/wss/internet/SubastasBienesMuebles" if not self.client.base_url else "/wps/portal/wss/internet/SubastasBienesMuebles"
            response = await self.client.get(url1)
            if response.status_code != 200:
                url2 = f"{self.BASE_URL}/wps/portal/wss/internet/SubastasBienes" if not self.client.base_url else "/wps/portal/wss/internet/SubastasBienes"
                response = await self.client.get(url2)
            
            if response.status_code == 200:
                html = response.text
                auctions = self.parse_auction_list(html)
            logger.info(f"Successfully fetched {len(auctions)} active auctions from TGSS.")
        except httpx.HTTPError as e:
            logger.error(f"Error fetching auctions from TGSS: {e}")
        except Exception as e:
            logger.error(f"Unexpected error during TGSS ingestion: {e}")
        return auctions

    def parse_auction_list(self, html: str) -> List[RawAuction]:
        """Parses TGSS HTML results into normalized RawAuction records."""
        tree = HTMLParser(html)
        results: List[RawAuction] = []

        cards = tree.css(".item-subasta") or tree.css("tr.fila-subasta") or tree.css("div.subasta-row") or tree.css("article") or tree.css("div[class*='subasta']")
        for idx, card in enumerate(cards, 1):
            try:
                title_node = card.css_first("h3, h4, a[href*='Subastas'], .titulo")
                if not title_node:
                    continue

                title = title_node.text(strip=True)
                lower_title = title.lower()

                if any(kw in lower_title for kw in ["finca", "vivienda", "piso", "local", "chalet", "parcela", "garaje"]):
                    continue

                link_node = card.css_first("a[href]")
                href = link_node.attributes.get("href", "") if link_node else ""
                full_url = href if href.startswith("http") else f"{self.BASE_URL}{href}"
                
                source_id = f"TGSS-{idx}"
                if href and "id=" in href:
                    source_id = f"TGSS-{href.split('id=')[-1].split('&')[0]}"

                desc_node = card.css_first(".descripcion, p, td:nth-child(2)")
                description = desc_node.text(strip=True) if desc_node else title

                price_node = card.css_first(".precio, .tipo-subasta, td:nth-child(3)")
                starting_bid = 0.0
                if price_node:
                    price_text = price_node.text(strip=True).replace(".", "").replace(",", ".").replace("€", "").strip()
                    try:
                        starting_bid = float(''.join(c for c in price_text if c.isdigit() or c == '.'))
                    except ValueError:
                        starting_bid = 0.0

                location_node = card.css_first(".provincia, .delegacion, td:nth-child(1)")
                location = location_node.text(strip=True) if location_node else "España"

                raw_auction = RawAuction(
                    portal_id=self.portal_id,
                    source_auction_id=source_id,
                    url=full_url,
                    title=title,
                    description=description,
                    category_hint="TGSS Embargos",
                    end_date=datetime.now(),
                    starting_bid=starting_bid,
                    location=location,
                    raw_payload={"title": title, "url": full_url}
                )
                results.append(raw_auction)
            except Exception as e:
                logger.warning(f"Error parsing TGSS listing item: {e}")
                continue

        return results

    async def close(self) -> None:
        if not self.is_external_client:
            await self.client.aclose()
