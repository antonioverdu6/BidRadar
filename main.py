import asyncio
import logging
import time
from src.ingestion.multi_portal_fetcher import MultiPortalFetcher
from src.processing.batch_processor import BatchProcessor
from src.alerts.alert_engine import AlertEngine

logging.basicConfig(level=logging.INFO, format="%(asctime)s - %(name)s - %(levelname)s - %(message)s")
logger = logging.getLogger(__name__)

async def main():
    logger.info("Starting Staging Batch ETL Multi-Portal Auction Tracker pipeline...")
    start_time = time.time()

    alert_engine = None
    try:
        alert_engine = AlertEngine()
    except ValueError as e:
        logger.warning(f"AlertEngine disabled: {e}.")

    # Phase 1: Ingest 100% of raw auction metadata & PDF texts and stage to disk (0 AI cost)
    logger.info("--- Phase 1: Ingestion & Raw Staging ---")
    staged_count = await MultiPortalFetcher.fetch_and_stage_raw_auctions()

    # Phase 2: Offline AI Batch Processing & Appraisal from local staged files
    logger.info("--- Phase 2: Offline AI Batch Processing & Appraisal ---")
    processed_auctions = await BatchProcessor.process_staged_auctions()

    from src.storage.database import DatabaseStorage
    db_stats = DatabaseStorage().get_stats()
    gold_count = db_stats.get("gold", 0)
    silver_count = db_stats.get("silver", 0)
    total_scanned = db_stats.get("total", 0)

    elapsed = time.time() - start_time
    if alert_engine:
        await alert_engine.send_daily_summary(total_scanned, gold_count, silver_count, elapsed)

    logger.info(
        f"Pipeline executed cleanly in {elapsed:.1f}s. "
        f"Staged: {staged_count}, Processed with AI: {len(processed_auctions)}, "
        f"GOLD: {gold_count}, SILVER: {silver_count}."
    )

if __name__ == "__main__":
    asyncio.run(main())
