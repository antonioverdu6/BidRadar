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



        if not auction.items:
            return False, "Auction has zero extracted items."

        # 1. Exclude Real Estate & Vehicles (High-rotation movable goods focus)
        real_estate_keywords = {
            "inmueble", "inmuebles", "vivienda", "viviendas", "local comercial", "finca", "fincas",
            "terreno", "terrenos", "garaje", "trastero", "piso", "pisos", "chalet", "suelo", "rústica",
            "rustica", "urbana", "polígono", "poligono", "parcela", "parcelas", "catastral", "real estate",
            "land", "piece of land", "plot", "parcel", "surface area", "square meters", "square metres",
            "m2", "sqm", "rustic", "boundary", "boundaries", "estate", "property"
        }
        for item in auction.items:
            cat_lower = (item.category or "").lower()
            desc_lower = (item.description or "").lower()

            if cat_lower in ["vehicles", "vehículos", "vehiculos", "cars", "coches"]:
                reason = f"Auction lot contains vehicle item '{item.brand or ''} {item.model or ''}' (user preference: no vehicles)."
                logger.info(f"Alert filter skipped auction {auction.auction_id}: {reason}")
                return False, reason

            if any(rek in cat_lower or rek in desc_lower for rek in real_estate_keywords):
                reason = f"Auction lot is real estate / property (user preference: high-rotation movable goods only)."
                logger.info(f"Alert filter skipped auction {auction.auction_id}: {reason}")
                return False, reason

        # 2. Exclude Subjective / Low-liquidity Art, Paintings & Collectibles
        art_keywords = {"arte", "art", "pintura", "pinturas", "painting", "paintings", "cuadro", "cuadros", "escultura", "esculturas", "obras de arte"}
        for item in auction.items:
            cat_lower = (item.category or "").lower()
            desc_lower = (item.description or "").lower()
            if any(ak in cat_lower or ak in desc_lower for ak in art_keywords):
                reason = f"Auction lot contains subjective art/painting item '{item.description}' (user preference: exclude subjective art)."
                logger.info(f"Alert filter skipped auction {auction.auction_id}: {reason}")
                return False, reason

        # 3. Check Maximum Expected Bid Price (EBP Budget Limit)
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
