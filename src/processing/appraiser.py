import logging
from src.core.models import Auction, AuctionValuation, OpportunityTier
from src.core.config import config

logger = logging.getLogger(__name__)

class Appraiser:
    CATEGORY_DISCOUNT_RATES = {
        "electronics": 0.60,
        "informática": 0.60,
        "tools": 0.50,
        "herramientas": 0.50,
        "maquinaria": 0.50,
        "stock": 0.45,
        "mercaderías": 0.45,
        "furniture": 0.40,
        "mobiliario": 0.40
    }

    @classmethod
    def estimate_heuristic_market_value(cls, valuation_amount: float, category_hint: str = "general") -> float:
        """Estimates deterministic baseline market value using category discount curves without LLM API calls."""
        cat_key = (category_hint or "").strip().lower()
        discount_rate = 0.50  # Default 50% discount curve
        
        for k, v in cls.CATEGORY_DISCOUNT_RATES.items():
            if k in cat_key:
                discount_rate = v
                break
                
        return valuation_amount * discount_rate

    @classmethod
    def is_promising_candidate(cls, valuation_amount: float, minimum_bid: float, category_hint: str = "general") -> bool:
        """Quick 0-token pre-screening filter to discard non-viable auctions before calling Gemini API."""
        if valuation_amount <= 0 and minimum_bid <= 0:
            return True  # If no appraisal metadata is set, pass to LLM

        ebp = minimum_bid if minimum_bid > 0 else (valuation_amount * 0.50)
        heuristic_emv = cls.estimate_heuristic_market_value(valuation_amount, category_hint)
        etc = ebp * config.DEFAULT_TRANSACTION_COST_PCT
        elc = 100.0  # Moderate default logistics
        
        investment = ebp + etc + elc
        enp = heuristic_emv - investment
        roi = (enp / investment * 100) if investment > 0 else 0.0
        
        # Candidate is promising if heuristic ROI reaches at least SILVER tier (>= 30% ROI and >= 200€ net profit)
        is_candidate = roi >= config.SILVER_ROI_THRESHOLD and enp >= config.SILVER_MIN_PROFIT
        if not is_candidate:
            logger.info(f"Heuristic pre-screening filter (0 Tokens): Auction discarded (ROI: {roi:.1f}%, Profit: {enp:.1f}€).")
        return is_candidate

    @staticmethod
    def appraise(auction: Auction) -> AuctionValuation:
        """Calculates the deterministic financial baseline for an auction."""
        
        # 1. Expected Bid Price (EBP)
        # Typically 50% of valuation if no minimum bid is set
        ebp = max(auction.minimum_bid, auction.valuation_amount * 0.50)
        
        # 2. Transaction Costs (ETC) - Default 10%
        etc = ebp * config.DEFAULT_TRANSACTION_COST_PCT
        
        # 3. Estimated Market Value (EMV) and Logistics (ELC) from items
        total_emv = 0.0
        total_elc = 0.0
        
        for item in auction.items:
            total_emv += item.estimated_market_value * item.quantity
            total_elc += config.LOGISTICS_COSTS.get(item.liquidity.value, 100.0)
            
        # 4. Expected Net Profit (ENP)
        total_investment = ebp + etc + total_elc
        enp = total_emv - total_investment
        
        # 5. ROI
        roi = (enp / total_investment * 100) if total_investment > 0 else 0.0
        
        # 6. Tier classification
        tier = OpportunityTier.TRASH
        if roi >= config.GOLD_ROI_THRESHOLD and enp >= config.GOLD_MIN_PROFIT:
            tier = OpportunityTier.GOLD
        elif roi >= config.SILVER_ROI_THRESHOLD and enp >= config.SILVER_MIN_PROFIT:
            tier = OpportunityTier.SILVER
            
        return AuctionValuation(
            expected_bid_price=ebp,
            transaction_costs=etc,
            logistics_costs=total_elc,
            risk_contingency_costs=0.0,
            expected_net_profit=enp,
            roi=roi,
            tier=tier
        )
