import logging
from typing import List, Optional
import httpx
from datetime import datetime
from src.ingestion.base_client import BaseAuctionClient
from src.core.models import RawAuction
from src.utils.http_client import get_async_client, build_url

logger = logging.getLogger(__name__)

EXCLUDED_KEYWORDS = [
    "piso", "vivienda", "finca", "terreno", "local", "nave", "edificio",
    "solar", "garaje", "parking", "parcela", "chatarra", "viviendas",
    "obras en curso", "suelo", "inmueble", "trastero"
]

VEHICLE_MACHINERY_KEYWORDS = [
    "maquinaria", "vehiculo", "coche", "furgoneta", "camion", "remolque",
    "carretilla", "torno", "cnc", "prensa", "linea de produccion", "herramientas"
]

IT_ELECTRONICS_KEYWORDS = [
    "ordenador", "portatil", "laptop", "servidor", "impresora", "movil",
    "informatica", "telefonia", "pantalla", "lote de portatiles"
]

class TradematClient(BaseAuctionClient):
    """Client for ingesting insolvency & liquidation auctions from Subastas Trademat (subastastrademat.com)."""

    BASE_URL = "https://www.subastastrademat.com"

    def __init__(self, timeout: int = 30, client: Optional[httpx.AsyncClient] = None):
        self.timeout = timeout
        self.is_external_client = client is not None
        self.client = client or get_async_client(timeout=float(timeout))

    @property
    def portal_id(self) -> str:
        return "trademat"

    async def fetch_active_auctions(self) -> List[RawAuction]:
        """Fetches and parses active tangible auction listings from Trademat JSON API."""
        logger.info("Fetching active auctions from Subastas Trademat...")
        auctions: List[RawAuction] = []

        try:
            url = build_url("/api/auctions/public/list", self.BASE_URL, self.client)
            response = await self.client.get(url, follow_redirects=True)
            if response.status_code == 200:
                json_data = response.json()
                auctions = self.parse_auction_api(json_data)
                logger.info(f"Successfully fetched {len(auctions)} active auctions from Subastas Trademat.")
        except httpx.HTTPError as e:
            logger.error(f"Error fetching auctions from Trademat: {e}")
        except Exception as e:
            logger.error(f"Unexpected error during Trademat ingestion: {e}")

        return auctions

    def parse_auction_api(self, data: dict) -> List[RawAuction]:
        """Parses API response payload into normalized RawAuction records with strict heuristic filtering."""
        results: List[RawAuction] = []
        
        response_obj = data.get("response", {})
        auction_items = response_obj.get("auctions_list", []) if isinstance(response_obj, dict) else []

        for item in auction_items:
            try:
                auction_id = str(item.get("id", ""))
                if not auction_id:
                    continue

                title = item.get("type", "") or item.get("title", "") or f"Subasta Trademat {auction_id}"
                location = item.get("province", "España") or "España"
                starting_bid = float(item.get("price", 0.0) or 0.0)

                lower_title = title.lower()
                # Strict noise & real estate heuristic exclusion
                if any(kw in lower_title for kw in EXCLUDED_KEYWORDS):
                    continue

                # Category classification
                if any(kw in lower_title for kw in VEHICLE_MACHINERY_KEYWORDS):
                    category_hint = "Vehicles & Industrial Machinery"
                elif any(kw in lower_title for kw in IT_ELECTRONICS_KEYWORDS):
                    category_hint = "IT & Electronics"
                else:
                    category_hint = "Insolvency & Industrial Liquidation"

                full_url = f"{self.BASE_URL}/subasta/{auction_id}"

                raw_auction = RawAuction(
                    portal_id=self.portal_id,
                    source_auction_id=auction_id,
                    url=full_url,
                    title=title,
                    description=title,
                    category_hint=category_hint,
                    end_date=datetime.now(),
                    starting_bid=starting_bid,
                    location=location,
                    raw_payload=item
                )
                results.append(raw_auction)
            except Exception as e:
                logger.warning(f"Error parsing Trademat API item: {e}")
                continue

        return results

    async def close(self) -> None:
        if not self.is_external_client:
            await self.client.aclose()
