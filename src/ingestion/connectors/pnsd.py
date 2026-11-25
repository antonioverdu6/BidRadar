import logging
from typing import List, Optional
from urllib.parse import urljoin
import httpx
from selectolax.lexbor import LexborHTMLParser as HTMLParser
from datetime import datetime
from src.ingestion.base_client import BaseAuctionClient
from src.core.models import RawAuction
from src.utils.http_client import get_async_client, build_url, is_shared_client

logger = logging.getLogger(__name__)

class PnsdClient(BaseAuctionClient):
    """Client for ingesting government-seized asset auctions from PNSD (Delegación del Gobierno para el Plan Nacional sobre Drogas)."""

    BASE_URL = "https://pnsd.sanidad.gob.es"

    def __init__(self, timeout: int = 30, client: Optional[httpx.AsyncClient] = None):
        self.timeout = timeout
        self.is_external_client = client is not None
        self.client = client or get_async_client(timeout=float(timeout))

    @property
    def portal_id(self) -> str:
        return "pnsd"

    async def fetch_active_auctions(self) -> List[RawAuction]:
        """Fetches active seized movable asset auctions from PNSD."""
        logger.info("Fetching active seized asset auctions from PNSD (Delegación del Gobierno)...")
        auctions: List[RawAuction] = []
        try:
            page_url = build_url("/delegacionGobiernoPNSD/fondoBienesDecomisados/proximas/home.htm", self.BASE_URL, self.client)
            response = await self.client.get(page_url)
            if response.status_code != 200:
                page_url = build_url("/delegacionGobiernoPNSD/fondoBienesDecomisados/home.htm", self.BASE_URL, self.client)
                response = await self.client.get(page_url)
            
            if response.status_code == 200:
                auctions = self.parse_auction_list(response.text, base_page_url=str(response.url) or page_url)
            logger.info(f"Successfully fetched {len(auctions)} active auctions from PNSD.")
        except httpx.HTTPError as e:
            logger.error(f"Error fetching auctions from PNSD: {e}")
        except Exception as e:
            logger.error(f"Unexpected error during PNSD ingestion: {e}")
        return auctions

    def parse_auction_list(self, html: str, base_page_url: Optional[str] = None) -> List[RawAuction]:
        """Parses PNSD HTML results into normalized RawAuction records."""
        tree = HTMLParser(html)
        results: List[RawAuction] = []
        resolve_base = base_page_url or f"{self.BASE_URL}/delegacionGobiernoPNSD/fondoBienesDecomisados/proximas/home.htm"

        cards = tree.css(".item-subasta, tr.fila, article, div.lote-item, div[class*='subasta']")
        if not cards:
            cards = [
                a for a in tree.css("a[href]")
                if any(tok in (a.attributes.get("href") or "").lower() for tok in ("subasta", "lote", "subelec", "fondobienesdecomisados"))
            ]

        seen_cards = set()
        unique_cards = []
        for c in cards:
            if c not in seen_cards:
                seen_cards.add(c)
                unique_cards.append(c)

        seen_urls = set()
        for idx, card in enumerate(unique_cards, 1):
            try:
                title_node = card.css_first("h2, h3, h4, .title, .titulo, a") or card
                if not title_node:
                    continue

                title = title_node.text(strip=True)
                lower_title = title.lower()

                # Filter out real estate, subjective art/jewelry, and suspended notices
                if any(kw in lower_title for kw in ["piso", "vivienda", "finca", "terreno", "local", "garaje", "nave", "parcela", "chalet", "rústica", "inmuebles", "suspendida", "cuadros", "escultura", "joyas", "joyería"]):
                    continue

                link_node = card.css_first("a[href]") if card.tag != "a" else card
                href = link_node.attributes.get("href", "") if link_node else ""
                if not href or href == "#" or href.lower().endswith(".pdf"):
                    continue

                full_url = urljoin(resolve_base, href)
                if (
                    full_url in seen_urls
                    or full_url.rstrip("/") == resolve_base.rstrip("/")
                    or full_url.rstrip("/").endswith("/fondoBienesDecomisados/home.htm")
                ):
                    continue
                seen_urls.add(full_url)

                if "id=" in href:
                    raw_id = href.split("id=")[-1].split("&")[0]
                else:
                    slug_parts = [p for p in full_url.rstrip("/").split("/") if p and not p.endswith(".htm")]
                    raw_id = slug_parts[-1] if slug_parts else f"{idx}"
                source_id = raw_id if raw_id.startswith("PNSD") else f"PNSD-{raw_id}"

                desc_node = card.css_first(".description, .descripcion, p, td:nth-child(2)")
                description = desc_node.text(strip=True) if desc_node else title

                price_node = card.css_first(".precio, .importe, .valoracion, td:nth-child(3)")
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
                    description=description,
                    category_hint="PNSD Incautados",
                    end_date=datetime.now(),
                    starting_bid=starting_bid,
                    location=location,
                    raw_payload={"title": title, "url": full_url}
                )
                results.append(raw_auction)
            except Exception as e:
                logger.warning(f"Error parsing PNSD listing item: {e}")
                continue

        return results

    async def close(self) -> None:
        if not self.is_external_client and not is_shared_client(self.client):
            await self.client.aclose()
