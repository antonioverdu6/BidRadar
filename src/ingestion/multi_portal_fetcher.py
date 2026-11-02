import logging
import asyncio
from typing import List, Dict, Any
from src.utils.http_client import get_async_client
from src.core.config import config
from src.ingestion.boe_client import BoeClient
from src.ingestion.boe_parser import BoeParser
from src.ingestion.connectors.escrapalia_client import EscrapaliaClient
from src.ingestion.connectors.escrapalia_parser import EscrapaliaParser
from src.ingestion.connectors.eactivos import EActivosClient
from src.ingestion.connectors.gobid import GobidClient
from src.ingestion.connectors.tgss import TgssClient
from src.ingestion.connectors.troostwijk import TroostwijkClient
from src.ingestion.connectors.activos_concursales import ActivosConcursalesClient
from src.ingestion.connectors.aeat import AeatClient
from src.ingestion.connectors.pnsd import PnsdClient
from src.ingestion.connectors.surplex import SurplexClient
from src.ingestion.connectors.trademat import TradematClient
from src.ingestion.connectors.industrial_discount import IndustrialDiscountClient
from src.ingestion.pdf_parser import PdfParser
from src.storage.storage import Storage

logger = logging.getLogger(__name__)

class MultiPortalFetcher:
    """Orchestrates Phase 1 raw data ingestion & staging from all 12 auction portals without AI calls."""

    REAL_ESTATE_KEYWORDS = {
        "inmueble", "inmuebles", "vivienda", "viviendas", "local comercial", "finca", "fincas",
        "terreno", "terrenos", "garaje", "trastero", "piso", "pisos", "chalet", "suelo", "rústica",
        "rustica", "urbana", "polígono", "poligono", "parcela", "parcelas", "catastral", "real estate",
        "land", "piece of land", "plot", "parcel", "surface area", "square meters", "square metres",
        "m2", "sqm", "rustic", "boundary", "boundaries", "estate", "property"
    }

    @classmethod
    def _contains_real_estate_signals(cls, text: str) -> bool:
        text_lower = (text or "").lower()
        return any(keyword in text_lower for keyword in cls.REAL_ESTATE_KEYWORDS)

    @classmethod
    async def fetch_and_stage_raw_auctions(cls) -> int:
        """Downloads 100% of raw auction metadata, descriptions, and PDF texts and stages them to disk (0 AI cost)."""
        shared_client = get_async_client()
        found_auctions: List[dict] = []
        seen_ids = set()

        # 1. Fetch BOE judicial auctions
        try:
            boe_client = BoeClient(client=shared_client)
            await boe_client.initialize_session()
            for state_code in ["PU", "EJ"]:
                for subcategory in config.TARGET_SUBCATEGORIES:
                    search_form = {
                        "campo[0]": "SUBASTA.ORIGEN", "dato[0]": "",
                        "campo[1]": "SUBASTA.AUTORIDAD", "dato[1]": "",
                        "campo[2]": "SUBASTA.ESTADO.CODIGO", "dato[2]": state_code,
                        "campo[3]": "BIEN.TIPO", "dato[3]": "",
                        "campo[4]": "BIEN.SUBTIPO", "dato[4]": subcategory,
                        "page_hits": "50", "accion": "Buscar"
                    }
                    list_html = await boe_client.post_search("/subastas_ava.php", form_data=search_form)
                    for item in BoeParser.parse_auction_list(list_html):
                        if item["auction_id"] not in seen_ids:
                            seen_ids.add(item["auction_id"])
                            item["source"] = "BOE"
                            found_auctions.append(item)
        except Exception as e:
            logger.error(f"Failed to fetch BOE auctions: {e}")

        # 2. Fetch Escrapalia batches (pages 1 to 3, up to 150 lots)
        try:
            esc_client = EscrapaliaClient(client=shared_client)
            for page in range(1, 4):
                esc_data = await esc_client.fetch_active_batches(page=page, page_size=50)
                batches = esc_data.get("data", []) or esc_data.get("items", []) or []
                if not batches:
                    break
                for b in batches:
                    if EscrapaliaParser.is_tangible_movable_lot(b):
                        summary = EscrapaliaParser.parse_batch_summary(b)
                        if summary["auction_id"] not in seen_ids:
                            seen_ids.add(summary["auction_id"])
                            found_auctions.append({
                                "source": "ESCRAPALIA",
                                "auction_id": summary["auction_id"],
                                "hash": summary["hash"],
                                "url": summary["url"]
                            })
        except Exception as e:
            logger.error(f"Failed to fetch Escrapalia lots: {e}")

        # 3. Fetch secondary connectors (e-Activos, Gobid, TGSS, Troostwijk, Activos Concursales, AEAT, PNSD, Surplex, Trademat, Industrial Discount)
        secondary_connectors = [
            ("e-Activos", EActivosClient(client=shared_client)),
            ("Gobid", GobidClient(client=shared_client)),
            ("TGSS", TgssClient(client=shared_client)),
            ("Troostwijk", TroostwijkClient(client=shared_client)),
            ("ActivosConcursales", ActivosConcursalesClient(client=shared_client)),
            ("AEAT", AeatClient(client=shared_client)),
            ("PNSD", PnsdClient(client=shared_client)),
            ("Surplex", SurplexClient(client=shared_client)),
            ("Trademat", TradematClient(client=shared_client)),
            ("IndustrialDiscount", IndustrialDiscountClient(client=shared_client))
        ]

        for name, conn in secondary_connectors:
            try:
                raw_list = await conn.fetch_active_auctions()
                for raw in raw_list:
                    if raw.source_auction_id not in seen_ids:
                        seen_ids.add(raw.source_auction_id)
                        raw_id = raw.source_auction_id
                        prefix = f"{conn.portal_id.upper()}-"
                        staged_id = raw_id.upper() if raw_id.upper().startswith(prefix) else f"{prefix}{raw_id}"
                        found_auctions.append({
                            "source": name.upper(),
                            "portal_id": conn.portal_id,
                            "portal_name": name,
                            "auction_id": staged_id,
                            "url": raw.url,
                            "title": raw.title,
                            "description": raw.description,
                            "starting_bid": raw.starting_bid,
                            "valuation_amount": raw.valuation_amount,
                            "deposit_amount": raw.deposit_amount,
                            "end_date": raw.end_date,
                            "location": raw.location
                        })
            except Exception as e:
                logger.error(f"Failed to fetch {name} lots: {e}")

        logger.info(f"Collected {len(found_auctions)} raw auction candidates across all 9 portals.")

        staged_count = 0

        # Stage raw data into local database / disk without any LLM calls
        for data in found_auctions:
            try:
                source = data.get("source", "BOE")
                auction_id = data["auction_id"]

                if Storage.exists(auction_id):
                    continue

                raw_desc = ""
                pdf_text_blocks: List[str] = []
                basic_info: Dict[str, Any] = {}
                portal_id = "boe"
                portal_name = "BOE (Judicial)"
                target_url = data.get("url", "")

                if source == "ESCRAPALIA":
                    esc_client = EscrapaliaClient(client=shared_client)
                    raw_detail = await esc_client.fetch_batch_detail(data["hash"])
                    if not raw_detail:
                        continue
                    esc_parsed = EscrapaliaParser.parse_batch_detail(raw_detail)
                    portal_id = "escrapalia"
                    portal_name = "Escrapalia"
                    target_url = esc_parsed["url"]
                    raw_desc = esc_parsed["raw_description"]
                    basic_info = esc_parsed

                elif source == "BOE":
                    if not data.get("url"):
                        continue
                    boe_client = BoeClient(client=shared_client)
                    detail_html = await boe_client.fetch_page(data["url"])
                    basic_info = BoeParser.parse_auction_detail(detail_html)
                    target_url = f"https://subastas.boe.es/{data['url'].lstrip('./')}"

                    bienes_rel_url = BoeParser.extract_bienes_url(detail_html)
                    raw_desc = BoeParser.parse_items_description(await boe_client.fetch_page(bienes_rel_url)) if bienes_rel_url else ""
                    if cls._contains_real_estate_signals(raw_desc):
                        continue

                    docs_rel_url = BoeParser.extract_documentos_url(detail_html)
                    html_sources = [detail_html]
                    if docs_rel_url:
                        html_sources.append(await boe_client.fetch_page(docs_rel_url))

                    for src_html in html_sources:
                        for pdf_url in BoeParser.extract_pdf_links(src_html):
                            pdf_bytes = await boe_client.fetch_bytes(pdf_url)
                            if pdf_bytes:
                                text = PdfParser.extract_text_from_pdf_bytes(pdf_bytes)
                                if text:
                                    pdf_text_blocks.append(text)

                else:
                    # All secondary connectors (e-Activos, Gobid, TGSS, Troostwijk, Activos Concursales, AEAT, PNSD, Surplex, Trademat, Industrial Discount, etc.)
                    portal_id = data.get("portal_id", source.lower())
                    portal_name = data.get("portal_name", source.title())
                    target_url = data.get("url", "")
                    raw_desc = f"{data.get('title', '')}\n\n{data.get('description', '')}".strip()
                    basic_info = {
                        "title": data.get("title", ""),
                        "starting_bid": data.get("starting_bid", 0.0),
                        "valuation_amount": data.get("valuation_amount", 0.0),
                        "deposit_amount": data.get("deposit_amount", 0.0),
                        "end_date": str(data.get("end_date")) if data.get("end_date") else None,
                        "location": data.get("location")
                    }

                Storage.save_staged_auction(
                    auction_id=auction_id,
                    portal_id=portal_id,
                    portal_name=portal_name,
                    url=target_url,
                    raw_description=raw_desc,
                    pdf_text_blocks=pdf_text_blocks,
                    basic_info=basic_info
                )
                staged_count += 1

            except Exception as e:
                logger.warning(f"Error staging raw auction {data.get('auction_id')}: {e}")
                continue

        logger.info(f"Phase 1 Complete: Staged {staged_count} new raw auctions locally (0 AI cost).")
        return staged_count
