import logging
from typing import List, Optional
import httpx
from selectolax.parser import HTMLParser
from datetime import datetime
from src.ingestion.base_client import BaseAuctionClient
from src.core.models import RawAuction
from src.utils.http_client import get_async_client, build_url

logger = logging.getLogger(__name__)

class TgssClient(BaseAuctionClient):
    """Client for ingesting seized movable asset auctions from Seguridad Social (TGSS)."""

    BASE_URL = "https://w6.seg-social.es"

    def __init__(self, timeout: int = 30, client: Optional[httpx.AsyncClient] = None):
        self.timeout = timeout
        self.is_external_client = client is not None
        self.client = client or get_async_client(timeout=float(timeout))

    @property
    def portal_id(self) -> str:
        return "tgss"

    async def fetch_active_auctions(self) -> List[RawAuction]:
        """Fetches active tangible movable auctions from Seguridad Social TGSS across all pagination pages."""
        logger.info("Fetching active seized asset auctions from TGSS (Seguridad Social)...")
        auctions: List[RawAuction] = []
        try:
            # Step 1: Establish session and load search form
            session_url = build_url("/subastas/SubaSeControladorInter?opcion=5", self.BASE_URL, self.client)
            await self.client.get(session_url)

            step1_url = build_url("/subastas/SubaSeControladorInter?opcion=2", self.BASE_URL, self.client)
            await self.client.get(step1_url)

            # Step 2: Submit search payload for movable categories (0211 Vehicles, 0212 Boats, 0215 Movable Goods)
            search_url = build_url("/subastas/SubaSeControladorInter", self.BASE_URL, self.client)
            search_payload = {
                "opcion": "10",
                "EMB_TIPOBIEN": ["0211", "0212", "0215"],
                "ok": "Continuar"
            }
            await self.client.post(search_url, data=search_payload)

            # Step 3: Paginate through TGSS auction result pages
            seen_ids = set()
            for page in range(1, 15):
                list_path = "/subastas/SubaSeControladorInter?opcion=8&tipoOperacion=1" if page == 1 else f"/subastas/SubaSeControladorInter?pagina={page}&opcion=8&tipoOperacion=1"
                list_url = build_url(list_path, self.BASE_URL, self.client)
                response = await self.client.get(list_url)
                if response.status_code != 200:
                    break

                page_auctions = self.parse_auction_list(response.text)
                if not page_auctions:
                    break

                new_count = 0
                for auc in page_auctions:
                    if auc.source_auction_id not in seen_ids:
                        seen_ids.add(auc.source_auction_id)
                        auctions.append(auc)
                        new_count += 1

                if new_count == 0:
                    break

            logger.info(f"Successfully fetched {len(auctions)} active seized movable auctions from TGSS across pages.")
        except httpx.HTTPError as e:
            logger.error(f"Error fetching auctions from TGSS: {e}")
        except Exception as e:
            logger.error(f"Unexpected error during TGSS ingestion: {e}")
        return auctions

    def parse_auction_list(self, html: str) -> List[RawAuction]:
        """Parses TGSS HTML results into normalized RawAuction records."""
        tree = HTMLParser(html)
        results: List[RawAuction] = []

        items_to_process = []
        cards = tree.css(".item-subasta, tr.fila-subasta, div.subasta-row, article")
        if cards:
            for c in cards:
                a = c.css_first("a[href]")
                if a:
                    items_to_process.append((a, c))
        else:
            links = [a for a in tree.css("a") if a.attributes.get("href") and ("EMB_ID=" in a.attributes.get("href") or "subasta" in a.attributes.get("href").lower())]
            for a in links:
                items_to_process.append((a, None))

        for idx, (link, card) in enumerate(items_to_process, 1):
            try:
                title_node = card.css_first("h3, h4, .titulo") if card else link
                title = title_node.text(strip=True) if title_node else link.text(strip=True)
                if not title:
                    title = "Subasta TGSS"

                lower_title = title.lower()

                # Filter out real estate assets
                if any(kw in lower_title for kw in ["finca", "vivienda", "piso", "local", "chalet", "parcela", "garaje", "nave", "suelo"]):
                    continue

                href = link.attributes.get("href", "")
                full_url = href if href.startswith("http") else f"{self.BASE_URL}{href}"

                source_id = f"TGSS-{idx}"
                if href and "EMB_ID=" in href:
                    source_id = f"TGSS-{href.split('EMB_ID=')[-1].split('&')[0]}"
                elif href and "id=" in href:
                    source_id = f"TGSS-{href.split('id=')[-1].split('&')[0]}"

                desc_node = card.css_first(".descripcion, p, td:nth-child(2)") if card else None
                description = desc_node.text(strip=True) if desc_node else title

                starting_bid = 0.0
                if card:
                    price_node = card.css_first(".precio, .tipo-subasta, td:nth-child(3)")
                    if price_node:
                        price_text = price_node.text(strip=True).replace(".", "").replace(",", ".").replace("€", "").strip()
                        try:
                            starting_bid = float(''.join(c for c in price_text if c.isdigit() or c == '.'))
                        except ValueError:
                            starting_bid = 0.0

                location_node = card.css_first(".provincia, .delegacion, td:nth-child(1)") if card else None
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
