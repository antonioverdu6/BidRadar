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
        if valuation_amount <= 0 or minimum_bid <= 0:
            return True  # If no explicit minimum bid is set, pass to LLM for full valuation

        ebp = minimum_bid
        heuristic_emv = cls.estimate_heuristic_market_value(valuation_amount, category_hint)
        etc = ebp * config.DEFAULT_TRANSACTION_COST_PCT
        elc = 100.0  # Moderate default logistics
        
        investment = ebp + etc + elc
        enp = heuristic_emv - investment
        roi = (enp / investment * 100) if investment > 0 else 0.0
        
        is_candidate = roi >= 15.0 and enp >= 100.0
        if not is_candidate:
            logger.info(f"Heuristic pre-screening filter (0 Tokens): Auction discarded (ROI: {roi:.1f}%, Profit: {enp:.1f}€).")
        return is_candidate

    @staticmethod
    def appraise(auction: Auction) -> AuctionValuation:
        """Calculates deterministic financial baseline with geofenced transport & VIP Watchlist intelligence."""
        
        # 1. Expected Bid Price (EBP)
        # Use minimum_bid if provided (> 0), otherwise standard legal 50% valuation baseline
        ebp = auction.minimum_bid if auction.minimum_bid > 0 else (auction.valuation_amount * 0.50)
        
        # 2. Transaction Costs (ETC) - Default 10%
        etc = ebp * config.DEFAULT_TRANSACTION_COST_PCT
        
        # 3. Geofencing Logistics (ELC) calculation
        user_loc = (config.USER_LOCATION or "").strip().lower()
        auction_loc = (auction.location or "").strip().lower()
        is_local = bool(user_loc and user_loc in auction_loc)

        total_emv = 0.0
        total_elc = 0.0
        is_vip_brand_match = False

        for item in auction.items:
            total_emv += item.estimated_market_value * item.quantity
            base_logistics = config.LOGISTICS_COSTS.get(item.liquidity.value, 100.0)
            
            # Local transport discount if auction is in user's home province
            if is_local:
                base_logistics *= 0.50
                
            total_elc += base_logistics

            # VIP Watchlist Brand matching
            item_brand = (item.brand or "").strip().lower()
            if item_brand and any(tb in item_brand for tb in config.TARGET_BRANDS):
                is_vip_brand_match = True

        # Fallback to category heuristic EMV if items have 0.0 EMV
        if total_emv <= 0.0 and auction.valuation_amount > 0:
            category_hint = auction.items[0].category if auction.items else "general"
            total_emv = Appraiser.estimate_heuristic_market_value(auction.valuation_amount, category_hint)
            if not auction.items and total_emv > 0:
                from src.core.models import ItemDetails, LiquidityCategory, HandlingCategory
                auction.items.append(
                    ItemDetails(
                        category="Movable Asset",
                        description=f"Lot valuation baseline based on appraisal ({auction.valuation_amount:.2f}€)",
                        estimated_market_value=total_emv,
                        liquidity=LiquidityCategory.MEDIUM,
                        handling_type=HandlingCategory.MANAGEABLE
                    )
                )

        # 4. Expected Net Profit (ENP)
        total_investment = ebp + etc + total_elc
        enp = total_emv - total_investment
        
        # 5. ROI calculation
        roi = (enp / total_investment * 100) if total_investment > 0 else 0.0
        
        # 6. Tier classification & VIP Watchlist upgrade
        tier = OpportunityTier.TRASH

        real_estate_keywords = {
            "inmueble", "inmuebles", "vivienda", "viviendas", "local comercial", "finca", "fincas",
            "terreno", "terrenos", "garaje", "trastero", "piso", "pisos", "chalet", "suelo", "rústica",
            "rustica", "urbana", "polígono", "poligono", "parcela", "parcelas", "catastral", "real estate",
            "land", "piece of land", "plot", "parcel", "surface area", "square meters", "square metres",
            "m2", "sqm", "rustic", "boundary", "boundaries", "estate", "property"
        }

        art_and_prints_keywords = {
            "print", "prints", "lámina", "láminas", "lamina", "laminas", "litografía", "litografia",
            "serigrafía", "serigrafia", "giclée", "giclee", "grabado", "grabados", "impresión", "impresion",
            "impresiones", "obra gráfica", "obra grafica", "póster", "poster", "arte", "art", "pintura",
            "pinturas", "cuadro", "cuadros", "óleo", "oleo", "lienzo", "lienzos", "canvas", "pop art",
            "street art", "street angel", "escultura", "esculturas", "antigüedad", "antigüedades", "joyas"
        }
        corporate_shares_keywords = {
            "participaciones", "participación social", "participaciones sociales", "participacion social",
            "acciones", "sociedad limitada", "s.l.", "sociedad anónima", "s.a.", "capital social"
        }

        has_excluded_asset = False
        context_texts = [(auction.url or "").lower(), (auction.auction_id or "").lower()]
        for item in auction.items:
            combined_text = f"{(item.category or '').lower()} {(item.description or '').lower()} {(item.specifications or '').lower()}"
            context_texts.append(combined_text)

        for text in context_texts:
            if any(rek in text for rek in real_estate_keywords):
                has_excluded_asset = True
                break
            if any(ak in text for ak in art_and_prints_keywords):
                has_excluded_asset = True
                break
            if any(csk in text for csk in corporate_shares_keywords):
                has_excluded_asset = True
                break

        # Discard extreme anomalies (hallucinated ROIs like 1,000,000% on 150€ bids)
        is_valuation_anomaly = roi > 2000.0 or (enp > 100000.0 and ebp < 1000.0)

        if not has_excluded_asset and not is_valuation_anomaly:
            if roi >= config.GOLD_ROI_THRESHOLD and enp >= config.GOLD_MIN_PROFIT:
                tier = OpportunityTier.GOLD
            elif roi >= config.SILVER_ROI_THRESHOLD and enp >= config.SILVER_MIN_PROFIT:
                tier = OpportunityTier.SILVER
                
            # Upgrade tier if lot contains high-demand VIP Watchlist brand
            if is_vip_brand_match and tier == OpportunityTier.SILVER:
                tier = OpportunityTier.GOLD
                logger.info(f"VIP Watchlist Boost: Upgraded auction {auction.auction_id} to GOLD tier.")

        return AuctionValuation(
            expected_bid_price=ebp,
            transaction_costs=etc,
            logistics_costs=total_elc,
            risk_contingency_costs=0.0,
            expected_net_profit=enp,
            roi=roi,
            tier=tier,
            is_vip_brand_match=is_vip_brand_match,
            is_local_opportunity=is_local
        )
