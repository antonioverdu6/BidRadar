import logging
from typing import Tuple
from src.core.models import Auction, OpportunityTier, HandlingCategory
from src.core.config import config

logger = logging.getLogger(__name__)

class AlertFilter:
    @staticmethod
    def should_alert(auction: Auction) -> Tuple[bool, str]:
        """Evaluates whether an auction matches user alert preferences (budget, categories, logistics handling)."""
        if not auction.valuation:
            return False, "Auction has no financial valuation."

        if auction.valuation.tier == OpportunityTier.TRASH:
            return False, f"Auction tier is {OpportunityTier.TRASH.value}."

        # 1. Exclude Vehicles (Explicit user preference: no cars/vehicles)
        for item in auction.items:
            if item.category and item.category.lower() in ["vehicles", "vehículos", "vehiculos", "cars", "coches"]:
                reason = f"Auction lot contains vehicle item '{item.brand or ''} {item.model or ''}' (user preference: no vehicles)."
                logger.info(f"Alert filter skipped auction {auction.auction_id}: {reason}")
                return False, reason

        # 2. Check Maximum Expected Bid Price (EBP Budget Limit)
        if config.ALERT_MAX_BID is not None and config.ALERT_MAX_BID > 0:
            if auction.valuation.expected_bid_price > config.ALERT_MAX_BID:
                reason = f"Expected bid price ({auction.valuation.expected_bid_price:,.2f} €) exceeds budget limit ({config.ALERT_MAX_BID:,.2f} €)."
                logger.info(f"Alert filter skipped auction {auction.auction_id}: {reason}")
                return False, reason

        # 2. Check Allowed Categories Filter
        if config.ALERT_ALLOWED_CATEGORIES:
            allowed_set = {c.lower() for c in config.ALERT_ALLOWED_CATEGORIES}
            has_matching_category = False
            for item in auction.items:
                if item.category and item.category.lower() in allowed_set:
                    has_matching_category = True
                    break
            
            if not has_matching_category:
                reason = f"Lot categories do not match user category preferences ({config.ALERT_ALLOWED_CATEGORIES})."
                logger.info(f"Alert filter skipped auction {auction.auction_id}: {reason}")
                return False, reason

        return True, "Auction satisfies all alert criteria."
