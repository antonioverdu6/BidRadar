import logging
import asyncio
from typing import List, Optional
from datetime import datetime
from src.core.models import Auction
from src.extractors.factory import ExtractorFactory
from src.valuation.appraiser import Appraiser
from src.valuation.market_pricer import MarketPricer
from src.alerts.alert_engine import AlertEngine
from src.storage.storage import Storage

logger = logging.getLogger(__name__)

class BatchProcessor:
    """Orchestrates Phase 2 Offline AI Batch Processing from staged local payloads to finalized Auctions."""

    @classmethod
    async def process_staged_auctions(cls, limit: int = 500) -> List[Auction]:
        staged_items = Storage.get_unprocessed_staged_auctions(limit)
        if not staged_items:
            logger.info("Phase 2: No unprocessed staged auctions found.")
            return []

        logger.info(f"Phase 2: Starting AI Batch Processing on {len(staged_items)} staged auction(s)...")

        extractor = ExtractorFactory.get_extractor()

        pricer = None
        try:
            pricer = MarketPricer()
        except ValueError as e:
            logger.warning(f"MarketPricer disabled: {e}.")

        alert_engine = None
        try:
            alert_engine = AlertEngine()
        except ValueError as e:
            logger.warning(f"AlertEngine disabled: {e}.")

        processed_auctions: List[Auction] = []

        for item in staged_items:
            auction_id = item["auction_id"]
            try:
                basic_info = item.get("basic_info") or {}
                
                end_date = None
                if basic_info.get("end_date"):
                    try:
                        end_date = datetime.fromisoformat(basic_info["end_date"])
                    except Exception:
                        end_date = None

                raw_desc = item.get("raw_description", "")
                source_title = basic_info.get("title") or basic_info.get("raw_title")
                if not source_title and raw_desc:
                    source_title = raw_desc.splitlines()[0].strip()[:140]

                auc = Auction(
                    auction_id=auction_id,
                    portal_id=item["portal_id"],
                    portal_name=item["portal_name"],
                    url=item["url"],
                    status=basic_info.get("status", "Active"),
                    start_date=datetime.now(),
                    end_date=end_date,
                    valuation_amount=float(basic_info.get("valuation_amount") or 0.0),
                    minimum_bid=float(basic_info.get("minimum_bid") or basic_info.get("starting_bid") or 0.0),
                    deposit_amount=float(basic_info.get("deposit_amount") or 0.0),
                    location=str(basic_info.get("location") or basic_info.get("location_province") or ""),
                    source_title=source_title,
                    source_details=raw_desc[:600] if raw_desc else None,
                    has_pdf_attachments=len(item.get("pdf_text_blocks", [])) > 0,
                    pdf_attachments_count=len(item.get("pdf_text_blocks", []))
                )

                # 1. Analyze PDF reports (if any)
                combined_pdf_text = "\n\n".join(item.get("pdf_text_blocks", []))
                if combined_pdf_text and extractor:
                    auc.pdf_analysis = extractor.analyze_pdf_report(combined_pdf_text)

                # 2. Extract structured items from raw description
                auc.items = extractor.extract_items_from_text(raw_desc) if extractor else []

                # Title & Description Anti-Garbage Enrichment
                from src.utils.text_cleaner import clean_html_text
                generic_placeholders = {"subasta tgss", "lote 1", "lote", "vehículo", "vehiculo", "bienes muebles", "subasta boe", "sin descripción", "sin descripcion"}
                for it in auc.items:
                    if not it.description or it.description.lower().strip() in generic_placeholders:
                        title_hint = basic_info.get("title") or basic_info.get("raw_title") or raw_desc.split("\n")[0]
                        if title_hint and len(title_hint.strip()) > 3:
                            it.description = clean_html_text(title_hint, max_length=150)

                # 3. Secondary market pricing enrichment & Financial appraisal
                if pricer:
                    auc = pricer.enrich_auction_items(auc)
                else:
                    auc.valuation = Appraiser.appraise(auc)

                # 5. Save finalized Auction contract
                Storage.save_auction(auc)
                Storage.mark_staged_processed(auction_id)
                processed_auctions.append(auc)

                # 6. Telegram alerts for GOLD/SILVER
                if auc.valuation:
                    tier_val = auc.valuation.tier.value
                    if alert_engine and tier_val in ["GOLD", "SILVER"]:
                        await alert_engine.send_auction_alert(auc)

            except Exception as e:
                logger.error(f"Error processing staged auction {auction_id}: {e}")
                Storage.mark_staged_processed(auction_id)
                continue

        logger.info(f"Phase 2 Complete: Successfully processed {len(processed_auctions)} auctions with AI engine.")
        return processed_auctions
