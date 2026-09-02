import logging
import asyncio
from typing import List
from src.core.models import Auction
from src.utils.http_client import get_async_client
from src.ingestion.client import BoeClient
from src.ingestion.parser import BoeParser
from src.ingestion.escrapalia_client import EscrapaliaClient
from src.ingestion.escrapalia_parser import EscrapaliaParser
from src.ingestion.eactivos_client import EActivosClient
from src.ingestion.gobid_client import GobidClient
from src.ingestion.tgss_client import TgssClient
from src.ingestion.troostwijk_client import TroostwijkClient
from src.ingestion.activos_concursales_client import ActivosConcursalesClient
from src.ingestion.aeat_client import AeatClient
from src.ingestion.pnsd_client import PnsdClient
from src.ingestion.pdf_parser import PdfParser
from src.processing.gemini_extractor import GeminiExtractor
from src.processing.appraiser import Appraiser

logger = logging.getLogger(__name__)

class MultiPortalFetcher:
    """Orchestrates ingestion from all 9 auction portals into normalized Auction models."""

    @classmethod
    async def fetch_all_active_auctions(cls) -> List[Auction]:
        shared_client = get_async_client()
        found_auctions: List[dict] = []
        seen_ids = set()

        extractor = None
        try:
            extractor = GeminiExtractor()
        except ValueError as e:
            logger.warning(f"GeminiExtractor disabled: {e}")

        # 1. Fetch BOE judicial auctions
        try:
            boe_client = BoeClient(client=shared_client)
            await boe_client.initialize_session()
            for state_code in ["PU", "EJ"]:
                search_form = {
                    "campo[0]": "SUBASTA.ORIGEN", "dato[0]": "",
                    "campo[1]": "SUBASTA.AUTORIDAD", "dato[1]": "",
                    "campo[2]": "SUBASTA.ESTADO.CODIGO", "dato[2]": state_code,
                    "campo[3]": "BIEN.TIPO", "dato[3]": "",
                    "campo[4]": "BIEN.SUBTIPO", "dato[4]": "",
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

        # 2. Fetch Escrapalia batches
        try:
            esc_client = EscrapaliaClient(client=shared_client)
            esc_data = await esc_client.fetch_active_batches(page=1, page_size=50)
            batches = esc_data.get("data", []) or esc_data.get("items", []) or []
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

        # 3. Fetch secondary connectors (e-Activos, Gobid, TGSS, Troostwijk, Activos Concursales, AEAT, PNSD)
        secondary_connectors = [
            ("e-Activos", EActivosClient(client=shared_client)),
            ("Gobid", GobidClient(client=shared_client)),
            ("TGSS", TgssClient(client=shared_client)),
            ("Troostwijk", TroostwijkClient(client=shared_client)),
            ("ActivosConcursales", ActivosConcursalesClient(client=shared_client)),
            ("AEAT", AeatClient(client=shared_client)),
            ("PNSD", PnsdClient(client=shared_client))
        ]

        for name, conn in secondary_connectors:
            try:
                raw_list = await conn.fetch_active_auctions()
                for raw in raw_list:
                    if raw.source_auction_id not in seen_ids:
                        seen_ids.add(raw.source_auction_id)
                        found_auctions.append({
                            "source": name.upper(),
                            "portal_id": conn.portal_id,
                            "portal_name": name,
                            "auction_id": f"{conn.portal_id.upper()}-{raw.source_auction_id}",
                            "url": raw.url,
                            "title": raw.title,
                            "description": raw.description,
                            "starting_bid": raw.starting_bid,
                            "end_date": raw.end_date,
                            "location": raw.location
                        })
            except Exception as e:
                logger.error(f"Failed to fetch {name} lots: {e}")

        logger.info(f"Collected {len(found_auctions)} raw auction candidates across all 9 portals.")

        # Build normalized Auction contracts
        normalized_auctions: List[Auction] = []

        for data in found_auctions:
            try:
                source = data.get("source", "BOE")
                auction_id = data["auction_id"]

                if source == "ESCRAPALIA":
                    esc_client = EscrapaliaClient(client=shared_client)
                    raw_detail = await esc_client.fetch_batch_detail(data["hash"])
                    if not raw_detail:
                        continue
                    esc_parsed = EscrapaliaParser.parse_batch_detail(raw_detail)
                    
                    if not Appraiser.is_promising_candidate(esc_parsed["valuation_amount"], esc_parsed["minimum_bid"], "mercaderías"):
                        continue

                    auc = Auction(
                        auction_id=auction_id,
                        portal_id="escrapalia",
                        portal_name="Escrapalia",
                        url=esc_parsed["url"],
                        status=esc_parsed["status"],
                        start_date=esc_parsed["start_date"],
                        end_date=esc_parsed["end_date"],
                        valuation_amount=esc_parsed["valuation_amount"],
                        minimum_bid=esc_parsed["minimum_bid"],
                        deposit_amount=esc_parsed["deposit_amount"],
                        location=esc_parsed.get("location_province") or "España"
                    )
                    raw_desc = esc_parsed["raw_description"]
                    auc.items = extractor.extract_items_from_text(raw_desc) if extractor else []
                    auc.valuation = Appraiser.appraise(auc)
                    normalized_auctions.append(auc)

                elif source in ["E-ACTIVOS", "GOBID", "TGSS", "TROOSTWIJK", "ACTIVCOSCONCURSALES", "AEAT", "PNSD"]:
                    val_amt = data.get("starting_bid", 0.0) * 2.0
                    min_bid = data.get("starting_bid", 0.0)

                    if not Appraiser.is_promising_candidate(val_amt, min_bid, "concursal"):
                        continue

                    auc = Auction(
                        auction_id=auction_id,
                        portal_id=data.get("portal_id", source.lower()),
                        portal_name=data.get("portal_name", source.title()),
                        url=data["url"],
                        status="Active",
                        end_date=data.get("end_date"),
                        valuation_amount=val_amt,
                        minimum_bid=min_bid,
                        location=data.get("location") or "España"
                    )
                    desc_text = f"{data.get('title', '')}\n\n{data.get('description', '')}"
                    auc.items = extractor.extract_items_from_text(desc_text) if extractor else []
                    auc.valuation = Appraiser.appraise(auc)
                    normalized_auctions.append(auc)

                else:  # BOE
                    boe_client = BoeClient(client=shared_client)
                    detail_html = await boe_client.fetch_page(data["url"])
                    basic_info = BoeParser.parse_auction_detail(detail_html)

                    val_amt = basic_info.get("valuation_amount", 0.0)
                    min_bid = basic_info.get("minimum_bid", 0.0)

                    if not Appraiser.is_promising_candidate(val_amt, min_bid, "general"):
                        continue

                    bienes_rel_url = BoeParser.extract_bienes_url(detail_html)
                    raw_description = BoeParser.parse_items_description(await boe_client.fetch_page(bienes_rel_url)) if bienes_rel_url else ""

                    pdf_text_blocks = []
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

                    auc = Auction(
                        auction_id=auction_id,
                        portal_id="boe",
                        portal_name="BOE (Judicial)",
                        url=f"https://subastas.boe.es/{data['url'].lstrip('./')}",
                        status=basic_info.get("status", "Active"),
                        end_date=basic_info.get("end_date"),
                        valuation_amount=val_amt,
                        minimum_bid=min_bid,
                        deposit_amount=basic_info.get("deposit_amount", 0.0),
                        has_pdf_attachments=len(pdf_text_blocks) > 0,
                        pdf_attachments_count=len(pdf_text_blocks)
                    )

                    combined_pdf_text = "\n\n".join(pdf_text_blocks)
                    if combined_pdf_text and extractor:
                        auc.pdf_analysis = extractor.analyze_pdf_report(combined_pdf_text)

                    auc.items = extractor.extract_items_from_text(raw_description) if extractor else []
                    auc.valuation = Appraiser.appraise(auc)
                    normalized_auctions.append(auc)

            except Exception as e:
                logger.warning(f"Error building normalized auction for {data.get('auction_id')}: {e}")
                continue

        return normalized_auctions
