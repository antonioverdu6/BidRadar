import logging
from typing import List, Optional
import httpx
from datetime import datetime
from src.ingestion.base_client import BaseAuctionClient
from src.core.models import RawAuction
from src.utils.http_client import get_async_client, build_url, is_shared_client

logger = logging.getLogger(__name__)

EXCLUDED_KEYWORDS = [
    "piso", "vivienda", "finca", "terreno", "local", "nave", "edificio",
    "solar", "garaje", "parking", "parcela", "chatarra", "viviendas",
    "obras en curso", "suelo", "inmueble", "trastero",
    "participaciones", "credito", "crédito", "derechos de", "unidad productiva"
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
            response = await self.client.get(url, params={"status": "Initiated"}, follow_redirects=True)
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

                status_val = str(item.get("status") or "").strip()
                if status_val and status_val.lower() != "initiated":
                    continue

                asset_type = (item.get("type") or item.get("title") or "").strip()
                name = (item.get("name") or "").strip()
                title = name or asset_type or f"Subasta Trademat {auction_id}"
                raw_desc = (item.get("description") or "").strip()

                province = (item.get("province") or "").strip()
                city = (item.get("city") or "").strip()
                address = (item.get("address") or "").strip()
                location_parts = [p for p in dict.fromkeys([city, province]) if p]
                location = ", ".join(location_parts) or "España"

                starting_bid = float(item.get("last_bid") or item.get("price") or 0.0)
                deposit_amount = float(item.get("deposit") or 0.0)
                fee_pct = float(item.get("fee") or 0.0)
                ref_code = (item.get("reference_code") or "").strip()

                end_date = None
                raw_end_date = item.get("end_date")
                if isinstance(raw_end_date, str) and raw_end_date.strip():
                    try:
                        parsed_end = datetime.fromisoformat(raw_end_date.strip().replace("Z", "+00:00"))
                        if parsed_end.tzinfo is not None:
                            parsed_end = parsed_end.replace(tzinfo=None)
                        if parsed_end < datetime.now():
                            continue
                        end_date = parsed_end
                    except ValueError:
                        pass

                lower_search_text = f"{asset_type} {name}".lower()
                # Strict noise & real estate heuristic exclusion
                if any(kw in lower_search_text for kw in EXCLUDED_KEYWORDS):
                    continue

                # Category classification
                if any(kw in lower_search_text for kw in VEHICLE_MACHINERY_KEYWORDS):
                    category_hint = "Vehicles & Industrial Machinery"
                elif any(kw in lower_search_text for kw in IT_ELECTRONICS_KEYWORDS):
                    category_hint = "IT & Electronics"
                else:
                    category_hint = asset_type or "Insolvency & Industrial Liquidation"

                desc_parts = []
                if asset_type and asset_type.lower() not in title.lower():
                    desc_parts.append(f"Categoría: {asset_type}")
                if name:
                    desc_parts.append(name)
                if raw_desc:
                    desc_parts.append(raw_desc)
                if address:
                    desc_parts.append(f"Dirección: {address} ({location})")
                elif location != "España":
                    desc_parts.append(f"Ubicación: {location}")
                if ref_code:
                    desc_parts.append(f"Ref: {ref_code}")
                if deposit_amount > 0:
                    desc_parts.append(f"Fianza: {deposit_amount:,.2f} €")
                if fee_pct > 0:
                    desc_parts.append(f"Comisión: {fee_pct:g}%")
                if end_date:
                    desc_parts.append(f"Cierre: {end_date.strftime('%d/%m/%Y %H:%M')}")
                description = ". ".join(dict.fromkeys(desc_parts)) or title

                image_url = None
                pdf_urls: List[str] = []
                conditions_path = item.get("conditions")
                if isinstance(conditions_path, str) and conditions_path.lower().endswith(".pdf"):
                    pdf_urls.append(f"{self.BASE_URL}{conditions_path}" if conditions_path.startswith("/") else conditions_path)
                for arch in item.get("archives") or []:
                    if not isinstance(arch, dict):
                        continue
                    arch_path = str(arch.get("path") or "")
                    if not arch_path:
                        continue
                    full_arch = f"{self.BASE_URL}{arch_path}" if arch_path.startswith("/") else arch_path
                    if arch.get("archive_type_id") == 2 and not image_url:
                        image_url = full_arch
                    elif arch_path.lower().endswith(".pdf"):
                        pdf_urls.append(full_arch)

                # Trademat SPA routes use /producto/:id for single assets and /pack/:id for bundled packs
                route_prefix = "pack" if item.get("auctions") else "producto"
                full_url = f"{self.BASE_URL}/{route_prefix}/{auction_id}"

                raw_auction = RawAuction(
                    portal_id=self.portal_id,
                    source_auction_id=auction_id,
                    url=full_url,
                    image_url=image_url,
                    title=title,
                    description=description,
                    category_hint=category_hint,
                    end_date=end_date or datetime.now(),
                    starting_bid=starting_bid,
                    deposit_amount=deposit_amount,
                    location=location,
                    pdf_urls=pdf_urls,
                    raw_payload=item
                )
                results.append(raw_auction)
            except Exception as e:
                logger.warning(f"Error parsing Trademat API item: {e}")
                continue

        return results

    async def close(self) -> None:
        if not self.is_external_client and not is_shared_client(self.client):
            await self.client.aclose()
