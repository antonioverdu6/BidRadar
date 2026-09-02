import asyncio
import logging
import time
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional, Set

from src.ingestion.client import BoeClient
from src.ingestion.parser import BoeParser
from src.ingestion.escrapalia_client import EscrapaliaClient
from src.ingestion.escrapalia_parser import EscrapaliaParser
from src.ingestion.eactivos_client import EActivosClient
from src.ingestion.gobid_client import GobidClient
from src.ingestion.tgss_client import TgssClient
from src.ingestion.troostwijk_client import TroostwijkClient
from src.ingestion.pdf_parser import PdfParser

from src.processing.gemini_extractor import GeminiExtractor
from src.processing.market_pricer import MarketPricer
from src.processing.appraiser import Appraiser
from src.utils.storage import Storage
from src.utils.alert_engine import AlertEngine
from src.core.models import Auction, OpportunityTier, ItemDetails
from src.core.config import config

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


async def fetch_boe_subcat(boe_client: BoeClient, state_code: str, subcat: str) -> List[Dict[str, Any]]:
    """Fetch BOE auction search results for a specific state code and subcategory."""
    search_path = "/subastas_ava.php"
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
    
    auctions = []
    try:
        list_html = await boe_client.post_search(search_path, form_data=search_form)
        page_count = 1
        
        while list_html and page_count <= config.MAX_SEARCH_PAGES:
            page_auctions = BoeParser.parse_auction_list(list_html)
            for item in page_auctions:
                item["source"] = "BOE"
                auctions.append(item)
            
            next_url = BoeParser.extract_next_page_url(list_html)
            if next_url and page_count < config.MAX_SEARCH_PAGES:
                page_count += 1
                list_html = await boe_client.fetch_page(next_url)
            else:
                break
    except Exception as e:
        logger.error(f"BOE query failed for state {state_code}, subcat {subcat}: {e}")
    return auctions


async def fetch_all_boe_auctions(boe_client: BoeClient) -> List[Dict[str, Any]]:
    """Fetch BOE auctions across active states and subcategories concurrently."""
    active_states = ["PU", "EJ", "PC"]
    tasks = [
        fetch_boe_subcat(boe_client, state_code, subcat)
        for state_code in active_states
        for subcat in config.TARGET_SUBCATEGORIES
    ]
    results = await asyncio.gather(*tasks, return_exceptions=True)
    all_boe = []
    for res in results:
        if isinstance(res, list):
            all_boe.extend(res)
    return all_boe


async def fetch_escrapalia_lots() -> List[Dict[str, Any]]:
    """Fetch active Escrapalia tangible movable lots."""
    logger.info("Querying Escrapalia active tangible movable lots...")
    esc_client = EscrapaliaClient()
    found = []
    try:
        esc_data = await esc_client.fetch_active_batches(page=1, page_size=50)
        batches = esc_data.get("data", []) or esc_data.get("items", []) or []
        for b in batches:
            if EscrapaliaParser.is_tangible_movable_lot(b):
                summary = EscrapaliaParser.parse_batch_summary(b)
                found.append({
                    "source": "ESCRAPALIA",
                    "auction_id": summary["auction_id"],
                    "hash": summary["hash"],
                    "url": summary["url"]
                })
        logger.info(f"Collected {len(found)} active tangible movable lots from Escrapalia.")
    except Exception as e:
        logger.error(f"Failed to fetch Escrapalia lots: {e}")
    finally:
        await esc_client.close()
    return found


async def fetch_eactivos_lots() -> List[Dict[str, Any]]:
    """Fetch active e-Activos tangible movable lots."""
    logger.info("Querying e-Activos active tangible movable lots...")
    eact_client = EActivosClient()
    found = []
    try:
        raw_auctions = await eact_client.fetch_active_auctions()
        for raw in raw_auctions:
            found.append({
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
        logger.info(f"Collected {len(found)} active tangible movable lots from e-Activos.")
    except Exception as e:
        logger.error(f"Failed to fetch e-Activos lots: {e}")
    finally:
        await eact_client.close()
    return found


async def fetch_gobid_lots() -> List[Dict[str, Any]]:
    """Fetch active Gobid tangible movable lots."""
    logger.info("Querying Gobid active tangible movable lots...")
    gobid_client = GobidClient()
    found = []
    try:
        raw_auctions = await gobid_client.fetch_active_auctions()
        for raw in raw_auctions:
            found.append({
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
        logger.info(f"Collected {len(found)} active tangible movable lots from Gobid.")
    except Exception as e:
        logger.error(f"Failed to fetch Gobid lots: {e}")
    finally:
        await gobid_client.close()
    return found


async def fetch_tgss_lots() -> List[Dict[str, Any]]:
    """Fetch active TGSS (Seguridad Social) tangible movable lots."""
    logger.info("Querying TGSS (Seguridad Social) active tangible movable lots...")
    tgss_client = TgssClient()
    found = []
    try:
        raw_auctions = await tgss_client.fetch_active_auctions()
        for raw in raw_auctions:
            found.append({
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
        logger.info(f"Collected {len(found)} active tangible movable lots from TGSS.")
    except Exception as e:
        logger.error(f"Failed to fetch TGSS lots: {e}")
    finally:
        await tgss_client.close()
    return found


async def fetch_troostwijk_lots() -> List[Dict[str, Any]]:
    """Fetch active Troostwijk Auctions tangible movable lots."""
    logger.info("Querying Troostwijk Auctions active tangible movable lots...")
    troost_client = TroostwijkClient()
    found = []
    try:
        raw_auctions = await troost_client.fetch_active_auctions()
        for raw in raw_auctions:
            found.append({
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
        logger.info(f"Collected {len(found)} active tangible movable lots from Troostwijk Auctions.")
    except Exception as e:
        logger.error(f"Failed to fetch Troostwijk lots: {e}")
    finally:
        await troost_client.close()
    return found


async def process_auction_item(
    auction_data: Dict[str, Any],
    boe_client: BoeClient,
    extractor: Optional[GeminiExtractor],
    pricer: Optional[MarketPricer],
    alert_engine: Optional[AlertEngine],
    semaphore: asyncio.Semaphore,
    state_lock: asyncio.Lock,
    stats: Dict[str, int]
) -> None:
    """Process a single auction item with bounded concurrency."""
    auction_id = auction_data["auction_id"]
    source = auction_data.get("source", "BOE")
    
    # 0-ms local DB check before acquiring worker slot or network IO
    if Storage.exists(auction_id):
        logger.info(f"Auction {auction_id} already processed. Skipping.")
        return
        
    async with semaphore:
        raw_description = ""
        pdf_text_blocks = []
        auction = None

        if source == "ESCRAPALIA":
            esc_client = EscrapaliaClient()
            try:
                raw_detail = await esc_client.fetch_batch_detail(auction_data["hash"])
                if not raw_detail:
                    return
                esc_parsed = EscrapaliaParser.parse_batch_detail(raw_detail)
                end_date = esc_parsed["end_date"]
                now_naive = datetime.now(timezone.utc).replace(tzinfo=None)
                if end_date and end_date.replace(tzinfo=None) < now_naive:
                    logger.info(f"Escrapalia lot {auction_id} concluded on {end_date}. Skipping closed lot.")
                    return

                if not Appraiser.is_promising_candidate(esc_parsed["valuation_amount"], esc_parsed["minimum_bid"], "mercaderías"):
                    return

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

        elif source in ["EACTIVOS", "GOBID", "TGSS", "TROOSTWIJK"]:
            portal_id = auction_data.get("portal_id", source.lower())
            portal_name = auction_data.get("portal_name", source.title())
            
            val_amt = auction_data.get("starting_bid", 0.0) * 2.0
            min_bid = auction_data.get("starting_bid", 0.0)
            
            if not Appraiser.is_promising_candidate(val_amt, min_bid, "concursal"):
                return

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
            
            if not Appraiser.is_promising_candidate(val_amt, min_bid, "general"):
                return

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
                return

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
            return

        if extractor:
            logger.info(f"Extracting items for {auction_id} using GeminiExtractor...")
            auction.items = extractor.extract_items(raw_description)
            if pdf_text_blocks:
                logger.info(f"Analyzing quantitative PDF insights for {auction_id}...")
                auction.pdf_analysis = extractor.analyze_pdf_text("\n".join(pdf_text_blocks))
        else:
            auction.items = [ItemDetails(description=raw_description[:300])]
        
        if pricer:
            auction = pricer.enrich_auction_items(auction)
        else:
            auction.valuation = Appraiser.appraise(auction)
        
        async with state_lock:
            Storage.save_auction(auction)
            stats["total_processed"] += 1
            
            if auction.valuation and auction.valuation.tier != OpportunityTier.TRASH:
                if auction.valuation.tier == OpportunityTier.GOLD:
                    stats["gold_count"] += 1
                elif auction.valuation.tier == OpportunityTier.SILVER:
                    stats["silver_count"] += 1

                logger.info(f"!!! OPPORTUNITY FOUND ({source}): {auction_id} - Tier: {auction.valuation.tier.value} - ROI: {auction.valuation.roi:.2f}%")
                if alert_engine:
                    await alert_engine.send_auction_alert(auction)


async def main():
    logger.info("Starting Multi-Portal Auction Tracker pipeline (BOE + Escrapalia + e-Activos + Gobid + TGSS + Troostwijk)...")
    
    boe_client = BoeClient()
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
    stats = {
        "gold_count": 0,
        "silver_count": 0,
        "total_processed": 0
    }
    found_auctions = []

    try:
        # Concurrent ingestion across all portals
        logger.info("Gathering active tangible movable lots from all 6 auction portals concurrently...")
        portal_results = await asyncio.gather(
            fetch_all_boe_auctions(boe_client),
            fetch_escrapalia_lots(),
            fetch_eactivos_lots(),
            fetch_gobid_lots(),
            fetch_tgss_lots(),
            fetch_troostwijk_lots(),
            return_exceptions=True
        )

        seen_auction_ids: Set[str] = set()
        for portal_batch in portal_results:
            if isinstance(portal_batch, list):
                for item in portal_batch:
                    aid = item.get("auction_id")
                    if aid and aid not in seen_auction_ids:
                        seen_auction_ids.add(aid)
                        found_auctions.append(item)

        logger.info(f"Total targeted tangible auctions collected across all portals: {len(found_auctions)}.")

        # Process detail parsing & appraisals with bounded concurrency (8 worker limit)
        semaphore = asyncio.Semaphore(8)
        state_lock = asyncio.Lock()
        
        tasks = [
            process_auction_item(
                item,
                boe_client,
                extractor,
                pricer,
                alert_engine,
                semaphore,
                state_lock,
                stats
            )
            for item in found_auctions
        ]
        
        await asyncio.gather(*tasks, return_exceptions=True)

        # Send daily summary digest
        elapsed = time.time() - start_time
        if alert_engine:
            await alert_engine.send_daily_summary(
                total_scanned=len(found_auctions),
                gold_count=stats["gold_count"],
                silver_count=stats["silver_count"],
                elapsed_time_sec=elapsed
            )

    except Exception as e:
        logger.error(f"Pipeline failed: {e}", exc_info=True)
        if alert_engine:
            try:
                elapsed = time.time() - start_time
                await alert_engine.send_daily_summary(
                    total_scanned=len(found_auctions),
                    gold_count=stats["gold_count"],
                    silver_count=stats["silver_count"],
                    elapsed_time_sec=elapsed
                )
            except Exception as summary_err:
                logger.error(f"Failed to send fallback daily summary: {summary_err}")
    finally:
        await boe_client.close()
        logger.info("Pipeline finished.")

if __name__ == "__main__":
    asyncio.run(main())
