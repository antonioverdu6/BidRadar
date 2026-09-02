import asyncio
import logging
import time
from datetime import datetime, timezone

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
from src.processing.market_pricer import MarketPricer
from src.processing.appraiser import Appraiser
from src.utils.storage import Storage
from src.utils.alert_engine import AlertEngine
from src.utils.http_client import get_async_client, close_shared_client
from src.core.models import Auction, OpportunityTier
from src.core.config import config

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

async def main():
    logger.info("Starting Multi-Portal Auction Tracker pipeline (BOE + Escrapalia + e-Activos + Gobid + TGSS + Troostwijk + Activos Concursales + AEAT + PNSD)...")
    
    shared_client = get_async_client()
    boe_client = BoeClient(client=shared_client)
    await boe_client.initialize_session()
    
    extractor = None
    try:
        extractor = GeminiExtractor()
    except ValueError as e:
        logger.warning(f"GeminiExtractor disabled: {e}. Set GEMINI_API_KEY in GitHub Repository Secrets.")

    pricer = None
    try:
        pricer = MarketPricer()
    except ValueError as e:
        logger.warning(f"MarketPricer disabled: {e}. Set GEMINI_API_KEY in GitHub Repository Secrets.")

    alert_engine = None
    try:
        alert_engine = AlertEngine()
    except ValueError as e:
        logger.warning(f"AlertEngine disabled: {e}. Set TELEGRAM_BOT_TOKEN and TELEGRAM_CHAT_ID in GitHub Repository Secrets.")
    
    start_time = time.time()
    gold_count = 0
    silver_count = 0
    total_processed = 0

    try:
        found_auctions = []
        seen_auction_ids = set()
        
        # 1a. Fetch BOE judicial auctions
        search_path = "/subastas_ava.php"
        active_states = ["PU", "EJ", "PC"]
        
        for state_code in active_states:
            for subcat in config.TARGET_SUBCATEGORIES:
                logger.info(f"Querying BOE state '{state_code}' & subcategory code '{subcat}'...")
                search_form = {
                    "campo[0]": "SUBASTA.ORIGEN",
                    "campo[1]": "SUBASTA.AUTORIDAD",
                    "campo[2]": "SUBASTA.ESTADO.CODIGO",
                    "dato[2]": state_code,
                    "campo[3]": "BIEN.TIPO",
                    "dato[3]": "M",
                    "dato[4]": subcat,
                    "page_hits": "50",
                    "accion": "Buscar"
                }
                
                list_html = await boe_client.post_search(search_path, form_data=search_form)
                page_count = 1
                
                while list_html and page_count <= config.MAX_SEARCH_PAGES:
                    page_auctions = BoeParser.parse_auction_list(list_html)
                    new_count = 0
                    for item in page_auctions:
                        if item["auction_id"] not in seen_auction_ids:
                            seen_auction_ids.add(item["auction_id"])
                            item["source"] = "BOE"
                            found_auctions.append(item)
                            new_count += 1
                    
                    if new_count > 0:
                        logger.info(f"BOE State '{state_code}' Subcat '{subcat}' Page {page_count}: {new_count} new auctions added.")
                    
                    next_url = BoeParser.extract_next_page_url(list_html)
                    if next_url and page_count < config.MAX_SEARCH_PAGES:
                        page_count += 1
                        list_html = await boe_client.fetch_page(next_url)
                    else:
                        break

        # 1b. Fetch Escrapalia active tangible movable lots
        logger.info("Querying Escrapalia active tangible movable lots...")
        esc_client = EscrapaliaClient(client=shared_client)
        try:
            esc_data = await esc_client.fetch_active_batches(page=1, page_size=50)
            batches = esc_data.get("data", []) or esc_data.get("items", []) or []
            esc_count = 0
            for b in batches:
                if EscrapaliaParser.is_tangible_movable_lot(b):
                    summary = EscrapaliaParser.parse_batch_summary(b)
                    if summary["auction_id"] not in seen_auction_ids:
                        seen_auction_ids.add(summary["auction_id"])
                        found_auctions.append({
                            "source": "ESCRAPALIA",
                            "auction_id": summary["auction_id"],
                            "hash": summary["hash"],
                            "url": summary["url"]
                        })
                        esc_count += 1
            logger.info(f"Collected {esc_count} active tangible movable lots from Escrapalia.")
        except Exception as e:
            logger.error(f"Failed to fetch Escrapalia lots: {e}")
        finally:
            await esc_client.close()

        # 1c. Fetch e-Activos active tangible movable lots
        logger.info("Querying e-Activos active tangible movable lots...")
        eact_client = EActivosClient(client=shared_client)
        try:
            eact_auctions = await eact_client.fetch_active_auctions()
            eact_count = 0
            for raw in eact_auctions:
                if raw.source_auction_id not in seen_auction_ids:
                    seen_auction_ids.add(raw.source_auction_id)
                    found_auctions.append({
                        "source": "EACTIVOS",
                        "portal_id": "eactivos",
                        "portal_name": "e-Activos (Concursal)",
                        "auction_id": f"EACTIVOS-{raw.source_auction_id}",
                        "url": raw.url,
                        "title": raw.title,
                        "description": raw.description,
                        "starting_bid": raw.starting_bid,
                        "end_date": raw.end_date
                    })
                    eact_count += 1
            logger.info(f"Collected {eact_count} active tangible movable lots from e-Activos.")
        except Exception as e:
            logger.error(f"Failed to fetch e-Activos lots: {e}")
        finally:
            await eact_client.close()

        # 1d. Fetch Gobid active tangible movable lots
        logger.info("Querying Gobid active tangible movable lots...")
        gobid_client = GobidClient(client=shared_client)
        try:
            gobid_auctions = await gobid_client.fetch_active_auctions()
            gobid_count = 0
            for raw in gobid_auctions:
                if raw.source_auction_id not in seen_auction_ids:
                    seen_auction_ids.add(raw.source_auction_id)
                    found_auctions.append({
                        "source": "GOBID",
                        "portal_id": "gobid",
                        "portal_name": "Gobid (Industrial)",
                        "auction_id": f"GOBID-{raw.source_auction_id}",
                        "url": raw.url,
                        "title": raw.title,
                        "description": raw.description,
                        "starting_bid": raw.starting_bid,
                        "end_date": raw.end_date
                    })
                    gobid_count += 1
            logger.info(f"Collected {gobid_count} active tangible movable lots from Gobid.")
        except Exception as e:
            logger.error(f"Failed to fetch Gobid lots: {e}")
        finally:
            await gobid_client.close()

        # 1e. Fetch TGSS active tangible movable lots
        logger.info("Querying TGSS (Seguridad Social) active tangible movable lots...")
        tgss_client = TgssClient(client=shared_client)
        try:
            tgss_auctions = await tgss_client.fetch_active_auctions()
            tgss_count = 0
            for raw in tgss_auctions:
                if raw.source_auction_id not in seen_auction_ids:
                    seen_auction_ids.add(raw.source_auction_id)
                    found_auctions.append({
                        "source": "TGSS",
                        "portal_id": "tgss",
                        "portal_name": "TGSS (Seguridad Social)",
                        "auction_id": raw.source_auction_id,
                        "url": raw.url,
                        "title": raw.title,
                        "description": raw.description,
                        "starting_bid": raw.starting_bid,
                        "end_date": raw.end_date
                    })
                    tgss_count += 1
            logger.info(f"Collected {tgss_count} active tangible movable lots from TGSS.")
        except Exception as e:
            logger.error(f"Failed to fetch TGSS lots: {e}")
        finally:
            await tgss_client.close()

        # 1f. Fetch Troostwijk active tangible movable lots
        logger.info("Querying Troostwijk Auctions active tangible movable lots...")
        troost_client = TroostwijkClient(client=shared_client)
        try:
            troost_auctions = await troost_client.fetch_active_auctions()
            troost_count = 0
            for raw in troost_auctions:
                if raw.source_auction_id not in seen_auction_ids:
                    seen_auction_ids.add(raw.source_auction_id)
                    found_auctions.append({
                        "source": "TROOSTWIJK",
                        "portal_id": "troostwijk",
                        "portal_name": "Troostwijk Auctions (UE)",
                        "auction_id": raw.source_auction_id,
                        "url": raw.url,
                        "title": raw.title,
                        "description": raw.description,
                        "starting_bid": raw.starting_bid,
                        "end_date": raw.end_date
                    })
                    troost_count += 1
            logger.info(f"Collected {troost_count} active tangible movable lots from Troostwijk Auctions.")
        except Exception as e:
            logger.error(f"Failed to fetch Troostwijk lots: {e}")
        finally:
            await troost_client.close()

        # 1g. Fetch Activos Concursales active tangible movable lots
        logger.info("Querying Activos Concursales active tangible movable lots...")
        act_con_client = ActivosConcursalesClient(client=shared_client)
        try:
            act_con_auctions = await act_con_client.fetch_active_auctions()
            act_con_count = 0
            for raw in act_con_auctions:
                if raw.source_auction_id not in seen_auction_ids:
                    seen_auction_ids.add(raw.source_auction_id)
                    found_auctions.append({
                        "source": "ACTIVOS_CONCURSALES",
                        "portal_id": "activos_concursales",
                        "portal_name": "Activos Concursales",
                        "auction_id": raw.source_auction_id,
                        "url": raw.url,
                        "title": raw.title,
                        "description": raw.description,
                        "starting_bid": raw.starting_bid,
                        "end_date": raw.end_date
                    })
                    act_con_count += 1
            logger.info(f"Collected {act_con_count} active tangible movable lots from Activos Concursales.")
        except Exception as e:
            logger.error(f"Failed to fetch Activos Concursales lots: {e}")
        finally:
            await act_con_client.close()

        # 1h. Fetch AEAT active tangible movable lots
        logger.info("Querying AEAT (Agencia Tributaria) active tangible movable lots...")
        aeat_client = AeatClient(client=shared_client)
        try:
            aeat_auctions = await aeat_client.fetch_active_auctions()
            aeat_count = 0
            for raw in aeat_auctions:
                if raw.source_auction_id not in seen_auction_ids:
                    seen_auction_ids.add(raw.source_auction_id)
                    found_auctions.append({
                        "source": "AEAT",
                        "portal_id": "aeat",
                        "portal_name": "AEAT (Agencia Tributaria)",
                        "auction_id": raw.source_auction_id,
                        "url": raw.url,
                        "title": raw.title,
                        "description": raw.description,
                        "starting_bid": raw.starting_bid,
                        "end_date": raw.end_date
                    })
                    aeat_count += 1
            logger.info(f"Collected {aeat_count} active tangible movable lots from AEAT.")
        except Exception as e:
            logger.error(f"Failed to fetch AEAT lots: {e}")
        finally:
            await aeat_client.close()

        # 1i. Fetch PNSD active tangible movable lots
        logger.info("Querying PNSD (Plan Nacional sobre Drogas) active tangible movable lots...")
        pnsd_client = PnsdClient(client=shared_client)
        try:
            pnsd_auctions = await pnsd_client.fetch_active_auctions()
            pnsd_count = 0
            for raw in pnsd_auctions:
                if raw.source_auction_id not in seen_auction_ids:
                    seen_auction_ids.add(raw.source_auction_id)
                    found_auctions.append({
                        "source": "PNSD",
                        "portal_id": "pnsd",
                        "portal_name": "PNSD (Plan Nacional sobre Drogas)",
                        "auction_id": raw.source_auction_id,
                        "url": raw.url,
                        "title": raw.title,
                        "description": raw.description,
                        "starting_bid": raw.starting_bid,
                        "end_date": raw.end_date
                    })
                    pnsd_count += 1
            logger.info(f"Collected {pnsd_count} active tangible movable lots from PNSD.")
        except Exception as e:
            logger.error(f"Failed to fetch PNSD lots: {e}")
        finally:
            await pnsd_client.close()

        logger.info(f"Total targeted tangible auctions collected across all 9 portals: {len(found_auctions)}.")

        # 2. Main processing & evaluation loop
        for auction_data in found_auctions:
            auction_id = auction_data["auction_id"]
            source = auction_data.get("source", "BOE")
            
            # Idempotency check (0-ms SQLite query)
            if Storage.exists(auction_id):
                logger.info(f"Auction {auction_id} already processed. Skipping.")
                continue
            
            total_processed += 1
            raw_description = ""
            pdf_text_blocks = []
            
            if source == "ESCRAPALIA":
                esc_client = EscrapaliaClient(client=shared_client)
                try:
                    raw_detail = await esc_client.fetch_batch_detail(auction_data["hash"])
                    if not raw_detail:
                        continue
                    esc_parsed = EscrapaliaParser.parse_batch_detail(raw_detail)
                    end_date = esc_parsed["end_date"]
                    now_naive = datetime.now(timezone.utc).replace(tzinfo=None)
                    if end_date and end_date.replace(tzinfo=None) < now_naive:
                        logger.info(f"Escrapalia lot {auction_id} concluded on {end_date}. Skipping closed lot.")
                        continue

                    # Tier 1 Heuristic Pre-screening (0 Tokens)
                    if not Appraiser.is_promising_candidate(esc_parsed["valuation_amount"], esc_parsed["minimum_bid"], "mercaderías"):
                        continue

                    auction = Auction(
                        auction_id=auction_id,
                        portal_id="escrapalia",
                        portal_name="Escrapalia",
                        url=esc_parsed["url"],
                        status=esc_parsed["status"],
                        start_date=esc_parsed["start_date"],
                        end_date=end_date,
                        valuation_amount=esc_parsed["valuation_amount"],
                        claim_amount=0.0,
                        minimum_bid=esc_parsed["minimum_bid"],
                        deposit_amount=esc_parsed["deposit_amount"],
                        has_pdf_attachments=False,
                        pdf_attachments_count=0
                    )
                    raw_description = esc_parsed["raw_description"]
                finally:
                    await esc_client.close()

            elif source in ["EACTIVOS", "GOBID", "TGSS", "TROOSTWIJK", "ACTIVOS_CONCURSALES", "AEAT", "PNSD"]:
                portal_id = auction_data.get("portal_id", source.lower())
                portal_name = auction_data.get("portal_name", source.title())
                
                val_amt = auction_data.get("starting_bid", 0.0) * 2.0
                min_bid = auction_data.get("starting_bid", 0.0)
                
                # Tier 1 Heuristic Pre-screening (0 Tokens)
                if not Appraiser.is_promising_candidate(val_amt, min_bid, "concursal"):
                    continue

                auction = Auction(
                    auction_id=auction_id,
                    portal_id=portal_id,
                    portal_name=portal_name,
                    url=auction_data["url"],
                    status="Active",
                    end_date=auction_data.get("end_date"),
                    valuation_amount=val_amt,
                    minimum_bid=min_bid,
                    deposit_amount=0.0
                )
                raw_description = f"{auction_data.get('title', '')}\n\n{auction_data.get('description', '')}"

            else:  # BOE
                detail_html = await boe_client.fetch_page(auction_data["url"])
                basic_info = BoeParser.parse_auction_detail(detail_html)
                
                val_amt = basic_info.get("valuation_amount", 0.0)
                min_bid = basic_info.get("minimum_bid", 0.0)
                
                # Tier 1 Heuristic Pre-screening (0 Tokens)
                if not Appraiser.is_promising_candidate(val_amt, min_bid, "general"):
                    continue

                bienes_rel_url = BoeParser.extract_bienes_url(detail_html)
                if bienes_rel_url:
                    items_html = await boe_client.fetch_page(bienes_rel_url)
                    raw_description = BoeParser.parse_items_description(items_html)
                else:
                    raw_description = ""

                docs_rel_url = BoeParser.extract_documentos_url(detail_html)
                html_sources_for_pdfs = [detail_html]
                if docs_rel_url:
                    docs_html = await boe_client.fetch_page(docs_rel_url)
                    html_sources_for_pdfs.append(docs_html)
                    
                for source_html in html_sources_for_pdfs:
                    pdf_urls = BoeParser.extract_pdf_links(source_html)
                    for pdf_url in pdf_urls:
                        logger.info(f"Downloading PDF attachment for {auction_id}: {pdf_url}...")
                        pdf_bytes = await boe_client.fetch_bytes(pdf_url)
                        if pdf_bytes:
                            extracted_pdf_text = PdfParser.extract_text_from_bytes(pdf_bytes)
                            if extracted_pdf_text:
                                pdf_text_blocks.append(extracted_pdf_text)
                                
                total_pdf_text = "\n".join(pdf_text_blocks).strip()
                if pdf_text_blocks:
                    logger.info(f"Appended text from {len(pdf_text_blocks)} PDF attachment(s) to auction {auction_id}.")
                    raw_description += "\n\n--- ATTACHED PDF EDICT/PERITO TEXT ---\n" + total_pdf_text
                
                end_date = basic_info.get("end_date")
                now_naive = datetime.now(timezone.utc).replace(tzinfo=None)
                if end_date and end_date.replace(tzinfo=None) < now_naive:
                    logger.info(f"Auction {auction_id} concluded on {end_date}. Skipping closed auction.")
                    continue

                auction = Auction(
                    auction_id=auction_id,
                    portal_id="boe",
                    portal_name="BOE (Judicial)",
                    url=config.BOE_BASE_URL + auction_data["url"],
                    status=basic_info.get("status", "Active"),
                    start_date=basic_info.get("start_date"),
                    end_date=end_date,
                    valuation_amount=val_amt,
                    claim_amount=basic_info.get("claim_amount", 0.0),
                    minimum_bid=min_bid,
                    deposit_amount=basic_info.get("deposit_amount", 0.0),
                    has_pdf_attachments=bool(pdf_text_blocks),
                    pdf_attachments_count=len(pdf_text_blocks),
                    pdf_extracted_text_length=len(total_pdf_text) if pdf_text_blocks else 0,
                    pdf_extracted_text_preview=total_pdf_text[:500] if pdf_text_blocks else None
                )

            if not raw_description.strip():
                logger.warning(f"No description found for auction {auction_id}. Skipping.")
                continue

            # 3. Extract structured items and quantitative PDF analysis via Gemini
            if extractor:
                logger.info(f"Extracting items for {auction_id} using GeminiExtractor...")
                auction.items = extractor.extract_items(raw_description)
                
                if pdf_text_blocks:
                    logger.info(f"Analyzing quantitative PDF insights for {auction_id}...")
                    auction.pdf_analysis = extractor.analyze_pdf_text("\n".join(pdf_text_blocks))
            else:
                from src.core.models import ItemDetails
                auction.items = [ItemDetails(description=raw_description[:300])]
            
            # 4. Enrich lot items with PriceCache / live market prices and appraise
            if pricer:
                auction = pricer.enrich_auction_items(auction)
            else:
                auction.valuation = Appraiser.appraise(auction)
            
            # 5. Persist to relational DB and send real-time alert if GOLD/SILVER
            Storage.save_auction(auction)
            
            if auction.valuation and auction.valuation.tier != OpportunityTier.TRASH:
                if auction.valuation.tier == OpportunityTier.GOLD:
                    gold_count += 1
                elif auction.valuation.tier == OpportunityTier.SILVER:
                    silver_count += 1

                logger.info(f"!!! OPPORTUNITY FOUND ({source}): {auction_id} - Tier: {auction.valuation.tier.value} - ROI: {auction.valuation.roi:.2f}%")
                if alert_engine:
                    await alert_engine.send_auction_alert(auction)

        # 6. Send friendly daily summary digest
        elapsed = time.time() - start_time
        if alert_engine:
            await alert_engine.send_daily_summary(
                total_scanned=len(found_auctions),
                gold_count=gold_count,
                silver_count=silver_count,
                elapsed_time_sec=elapsed
            )

    except Exception as e:
        logger.error(f"Pipeline failed: {e}", exc_info=True)
        if alert_engine:
            try:
                elapsed = time.time() - start_time
                await alert_engine.send_daily_summary(
                    total_scanned=len(found_auctions) if 'found_auctions' in locals() else 0,
                    gold_count=gold_count if 'gold_count' in locals() else 0,
                    silver_count=silver_count if 'silver_count' in locals() else 0,
                    elapsed_time_sec=elapsed
                )
            except Exception as summary_err:
                logger.error(f"Failed to send fallback daily summary: {summary_err}")
    finally:
        await boe_client.close()
        await close_shared_client()
        logger.info("Pipeline finished.")

if __name__ == "__main__":
    asyncio.run(main())
