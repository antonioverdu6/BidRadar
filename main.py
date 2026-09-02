import asyncio
import logging
import time
from src.ingestion.multi_portal_fetcher import MultiPortalFetcher
from src.processing.market_pricer import MarketPricer
from src.utils.alert_engine import AlertEngine
from src.utils.storage import Storage

logging.basicConfig(level=logging.INFO, format="%(asctime)s - %(name)s - %(levelname)s - %(message)s")
logger = logging.getLogger(__name__)

async def main():
    logger.info("Starting Multi-Portal Auction Tracker pipeline...")
    start_time = time.time()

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

    # 1. Ingest & normalize active tangible auctions across all 9 portals
    auctions = await MultiPortalFetcher.fetch_all_active_auctions()
    
    gold_count = 0
    silver_count = 0
    total_processed = 0

    # 2. Enrich, save, and alert
    for auction in auctions:
        if Storage.exists(auction.auction_id):
            logger.info(f"Auction {auction.auction_id} already processed. Skipping.")
            continue

        total_processed += 1

        if pricer:
            auction = pricer.enrich_auction_items(auction)

        Storage.save_auction(auction)

        if auction.valuation:
            tier_val = auction.valuation.tier.value
            if tier_val == "GOLD":
                gold_count += 1
            elif tier_val == "SILVER":
                silver_count += 1

            if alert_engine and tier_val in ["GOLD", "SILVER"]:
                await alert_engine.send_auction_alert(auction)

    elapsed = time.time() - start_time
    if alert_engine:
        await alert_engine.send_daily_summary(len(auctions), gold_count, silver_count, elapsed)

    logger.info(f"Pipeline executed cleanly in {elapsed:.1f}s. Scanned: {len(auctions)}, GOLD: {gold_count}, SILVER: {silver_count}.")

if __name__ == "__main__":
    asyncio.run(main())
