import asyncio
import logging
import re
from typing import Dict, List, Optional
from datetime import datetime
import httpx
from selectolax.lexbor import LexborHTMLParser as HTMLParser
from src.ingestion.base_client import BaseAuctionClient
from src.core.models import RawAuction
from src.utils.http_client import TGSS_SEARCH_URL, get_async_client, build_url, is_shared_client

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

                await self._enrich_page_details(page_auctions)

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
        """Parses TGSS HTML results into normalized RawAuction records with table structure support."""
        tree = HTMLParser(html)
        results: List[RawAuction] = []
        seen_ids = set()

        def clean_price(s: str) -> float:
            if not s or s == "-":
                return 0.0
            clean = re.sub(r"[^\d,]", "", s).replace(",", ".")
            try:
                return float(clean)
            except ValueError:
                return 0.0

        # Step 1: Priority parsing from TGSS data tables
        for table in tree.css("table"):
            caption_node = table.css_first("caption")
            caption = caption_node.text(strip=True) if caption_node else ""
            category_hint = "TGSS Embargos"
            location = "España"
            if "-" in caption:
                parts = caption.split("-")
                category_hint = parts[0].strip()
                if len(parts) > 1:
                    location = parts[1].strip()

            for row in table.css("tr"):
                cells = row.css("td")
                if len(cells) < 3:
                    continue

                link_node = row.css_first("a[href]")
                if not link_node:
                    continue

                href = link_node.attributes.get("href", "")
                if "EMB_ID=" not in href:
                    continue

                emb_id = href.split("EMB_ID=")[-1].split("&")[0]
                source_id = f"TGSS-{emb_id}"
                if source_id in seen_ids:
                    continue

                title = link_node.text(strip=True)
                if not title:
                    continue

                lower_title = title.lower()
                # Filter out real estate assets
                if any(kw in lower_title for kw in ["finca", "vivienda", "piso", "local", "chalet", "parcela", "garaje", "nave", "suelo", "trastero", "aparcamiento"]):
                    continue

                detail_url = href if href.startswith("http") else f"{self.BASE_URL}{href}"

                model = cells[1].text(strip=True) if len(cells) > 1 else ""
                tasacion_str = cells[2].text(strip=True) if len(cells) > 2 else ""
                cargas_str = cells[3].text(strip=True) if len(cells) > 3 else ""
                lote_str = cells[4].text(strip=True) if len(cells) > 4 else ""
                tipo_enajenac_str = cells[5].text(strip=True) if len(cells) > 5 else ""
                fecha_subasta_str = cells[6].text(strip=True) if len(cells) > 6 else ""

                valuation_amount = clean_price(tasacion_str)
                starting_bid = clean_price(tipo_enajenac_str)
                if starting_bid == 0.0 and valuation_amount > 0:
                    starting_bid = valuation_amount

                end_date = None
                if fecha_subasta_str:
                    for fmt in ("%d/%m/%Y %H:%M", "%d/%m/%Y"):
                        try:
                            end_date = datetime.strptime(fecha_subasta_str.strip(), fmt)
                            break
                        except ValueError:
                            pass
                if not end_date:
                    end_date = datetime.now()

                desc_parts = [title]
                if model and model != "-":
                    desc_parts.append(f"Modelo/Matrícula: {model}")
                if tasacion_str and tasacion_str != "-":
                    desc_parts.append(f"Tasación: {tasacion_str}")
                if cargas_str and cargas_str != "-":
                    desc_parts.append(f"Cargas: {cargas_str}")
                clean_lote = re.sub(r"\s+", " ", lote_str).strip()
                if clean_lote:
                    desc_parts.append(clean_lote)
                if fecha_subasta_str:
                    desc_parts.append(f"Fecha Subasta: {fecha_subasta_str}")
                description = ". ".join(desc_parts)

                seen_ids.add(source_id)
                # Store the stateless advanced search URL because opcion=13&EMB_ID=... is session-bound and fails in external browsers
                results.append(RawAuction(
                    portal_id=self.portal_id,
                    source_auction_id=source_id,
                    url=TGSS_SEARCH_URL,
                    title=title,
                    description=description,
                    category_hint=category_hint,
                    end_date=end_date,
                    starting_bid=starting_bid,
                    valuation_amount=valuation_amount,
                    location=location,
                    raw_payload={
                        "title": title,
                        "url": TGSS_SEARCH_URL,
                        "detail_url": detail_url,
                        "model": model,
                        "tasacion": valuation_amount,
                        "cargas": cargas_str,
                        "fecha_subasta": fecha_subasta_str
                    }
                ))

        # Step 2: Fallback for generic card containers (and unit test mocks)
        if not results:
            cards = tree.css(".item-subasta, tr.fila-subasta, div.subasta-row, article")
            items_to_process = []
            if cards:
                for c in cards:
                    a = c.css_first("a[href]")
                    if a:
                        items_to_process.append((a, c))
            else:
                links = [a for a in tree.css("a") if a.attributes.get("href") and "EMB_ID=" in a.attributes.get("href")]
                for a in links:
                    items_to_process.append((a, None))

            for idx, (link, card) in enumerate(items_to_process, 1):
                try:
                    title_node = card.css_first("h3, h4, .titulo") if card else link
                    title = title_node.text(strip=True) if title_node else link.text(strip=True)
                    if not title or len(title) < 3:
                        title = "Subasta TGSS"

                    lower_title = title.lower()
                    if any(kw in lower_title for kw in ["finca", "vivienda", "piso", "local", "chalet", "parcela", "garaje", "nave", "suelo", "trastero"]):
                        continue

                    href = link.attributes.get("href", "")
                    detail_url = href if href.startswith("http") else f"{self.BASE_URL}{href}"

                    source_id = f"TGSS-{idx}"
                    if href and "EMB_ID=" in href:
                        source_id = f"TGSS-{href.split('EMB_ID=')[-1].split('&')[0]}"
                    elif href and "id=" in href:
                        source_id = f"TGSS-{href.split('id=')[-1].split('&')[0]}"

                    if source_id in seen_ids:
                        continue
                    seen_ids.add(source_id)

                    desc_node = card.css_first(".descripcion, p, td:nth-child(2)") if card else None
                    description = desc_node.text(strip=True) if desc_node else title

                    starting_bid = 0.0
                    if card:
                        price_node = card.css_first(".precio, .tipo-subasta, td:nth-child(3)")
                        if price_node:
                            starting_bid = clean_price(price_node.text(strip=True))

                    location_node = card.css_first(".provincia, .delegacion, td:nth-child(1)") if card else None
                    location = location_node.text(strip=True) if location_node else "España"

                    raw_auction = RawAuction(
                        portal_id=self.portal_id,
                        source_auction_id=source_id,
                        url=TGSS_SEARCH_URL,
                        title=title,
                        description=description,
                        category_hint="TGSS Embargos",
                        end_date=datetime.now(),
                        starting_bid=starting_bid,
                        valuation_amount=starting_bid,
                        location=location,
                        raw_payload={"title": title, "url": TGSS_SEARCH_URL, "detail_url": detail_url}
                    )
                    results.append(raw_auction)
                except Exception as e:
                    logger.warning(f"Error parsing TGSS fallback item: {e}")
                    continue

        return results

    @staticmethod
    def parse_auction_detail(html: str) -> Dict[str, str]:
        """Extracts identifying dossier fields from a TGSS lot detail page (opcion=13)."""
        tree = HTMLParser(html)
        details: Dict[str, str] = {}
        for dt_node in tree.css("dl dt"):
            dd_node = dt_node.next
            while dd_node is not None and dd_node.tag != "dd":
                dd_node = dd_node.next
            if dd_node is None:
                continue
            key = re.sub(r"\s+", " ", dt_node.text(strip=True)).rstrip(":").strip()
            val = re.sub(r"\s+", " ", dd_node.text(strip=True)).strip()
            if key and val:
                details[key] = val
        return details

    async def _enrich_page_details(self, page_auctions: List[RawAuction]) -> None:
        """Fetches detail pages while the active session holds the current result page's EMB_IDs."""
        sem = asyncio.Semaphore(6)

        async def _enrich_one(auc: RawAuction) -> None:
            detail_url = auc.raw_payload.get("detail_url")
            if not detail_url or "EMB_ID=" not in detail_url:
                return
            async with sem:
                try:
                    resp = await self.client.get(detail_url)
                    if resp.status_code != 200 or "Se ha perdido la sesi" in resp.text or "Error al abrir" in resp.text:
                        return
                    parsed = self.parse_auction_detail(resp.text)
                    if not parsed:
                        return
                    auc.raw_payload["details"] = parsed
                    extra_parts = []
                    for field in ("Expediente", "Unidad de Recaudación Ejecutiva", "Lugar", "Matrícula", "Bastidor", "Descripción Detallada"):
                        val = parsed.get(field)
                        if val and val not in auc.description:
                            label = "URE" if field == "Unidad de Recaudación Ejecutiva" else field
                            extra_parts.append(f"{label}: {val}")
                    if extra_parts:
                        auc.description = f"{auc.description}. " + ". ".join(extra_parts)
                except Exception as e:
                    logger.debug(f"TGSS detail enrichment skipped for {auc.source_auction_id}: {e}")

        await asyncio.gather(*(_enrich_one(a) for a in page_auctions))

    async def close(self) -> None:
        if not self.is_external_client and not is_shared_client(self.client):
            await self.client.aclose()
