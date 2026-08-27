import logging
from typing import List, Optional
import httpx
from selectolax.parser import HTMLParser
from datetime import datetime
from src.ingestion.base_client import BaseAuctionClient
from src.core.models import RawAuction

logger = logging.getLogger(__name__)

class EActivosClient(BaseAuctionClient):
    """Client for ingesting liquidation & bankruptcy auctions from e-Activos (eactivos.com)."""

    BASE_URL = "https://www.eactivos.com"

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
        return "eactivos"

    async def fetch_active_auctions(self) -> List[RawAuction]:
        """Fetches and parses active tangible auction listings from e-Activos."""
        logger.info("Fetching active liquidation auctions from e-Activos...")
        auctions: List[RawAuction] = []
        try:
            response = await self.client.get("/listado-de-lotes")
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
        
        # e-Activos card selectors
        cards = tree.css(".card-subasta, .item-subasta, .subasta-box, article.subasta")
        if not cards:
            # Fallback to generic grid/card container matching
            cards = tree.css("div[class*='subasta'], div[class*='auction']")

        for card in cards:
            try:
                title_node = card.css_first("h2, h3, .title, .subasta-titulo, a[class*='title']")
                link_node = card.css_first("a[href*='/subasta/'], a[href*='/lote/']") or title_node
                
                if not link_node:
                    continue

                href = link_node.attributes.get("href", "")
                full_url = href if href.startswith("http") else f"{self.BASE_URL}{href}"
                
                # Extract auction ID from URL
                source_id = href.rstrip("/").split("/")[-1] if href else f"eactivos_{len(results)+1}"
                
                title = title_node.text(strip=True) if title_node else "Subasta e-Activos"
                
                # Filter out real estate / inmuebles if title matches real estate keywords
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
        await self.client.aclose()
