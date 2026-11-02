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

        # 1. Exclude Real Estate (High-rotation movable goods and vehicles focus)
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

            if any(rek in cat_lower or rek in desc_lower for rek in real_estate_keywords):
                reason = f"Auction lot is real estate / property (user preference: high-rotation movable goods and vehicles only)."
                logger.info(f"Alert filter skipped auction {auction.auction_id}: {reason}")
                return False, reason

        # 2. Exclude Corporate Shares / Company Participations (User preference: no equity/shares)
        corporate_shares_keywords = {
            "participaciones", "participación social", "participaciones sociales", "participacion social",
            "participación en entidad", "participacion en entidad", "acciones", "sociedad limitada",
            "s.l.", "sociedad anónima", "sociedad anonima", "s.a.", "capital social", "cuotas participativas",
            "derechos de crédito", "derechos de credito", "crédito litigioso", "credito litigioso",
            "equity", "shares", "corporate shares", "social shares"
        }
        for item in auction.items:
            cat_lower = (item.category or "").lower()
            desc_lower = (item.description or "").lower()

            if any(csk in cat_lower or csk in desc_lower for csk in corporate_shares_keywords):
                reason = f"Auction lot contains corporate shares / company participations '{item.description}' (user preference: no corporate participations)."
                logger.info(f"Alert filter skipped auction {auction.auction_id}: {reason}")
                return False, reason

        # 3. Exclude Art, Prints, Paintings, Sculptures & Subjective Collectibles
        art_and_prints_keywords = {
            # Prints, lithographs, digital & graphic works
            "print", "prints", "lámina", "láminas", "lamina", "laminas", "litografía", "litografia",
            "litografías", "litografias", "serigrafía", "serigrafia", "serigrafías", "serigrafias",
            "giclée", "giclee", "grabado", "grabados", "xilografía", "aguafuerte", "impresión", "impresion",
            "impresiones", "obra gráfica", "obra grafica", "póster", "poster", "posters", "cartel", "carteles",
            "tirada limitada", "edición limitada", "edicion limitada", "ejemplar numerado", "ejemplares numerados",
            # Fine art, paintings, canvas
            "arte", "art", "pintura", "pinturas", "cuadro", "cuadros", "óleo", "oleo", "lienzo", "lienzos",
            "canvas", "acrílico", "acrilico", "acuarela", "acuarelas", "dibujo", "dibujos", "boceto", "bocetos",
            "obra de arte", "obras de arte", "obra pictórica", "obra pictorica", "obra original", "obra única",
            "obra unica", "firmada a mano", "firmado por el artista", "certificado de autenticidad", "autenticidad",
            # Pop art, street art & sculptures
            "pop art", "street art", "street angel", "escultura", "esculturas", "sculpture", "sculptures",
            "estatua", "estatuas", "talla en madera", "figuras de pop art", "figura decorativa", "figuras decorativas",
            # Collectibles & Jewelry
            "antigüedad", "antiguedad", "antigüedades", "antiguedades", "numismática", "numismatica",
            "filatelia", "reliquia", "reliquias", "joya", "joyas", "joyería", "joyeria", "lingote", "lingotes"
        }

        context_texts = [
            (auction.url or "").lower(),
            (auction.auction_id or "").lower()
        ]
        for item in auction.items:
            combined_item = f"{(item.category or '').lower()} {(item.description or '').lower()} {(item.specifications or '').lower()}"
            context_texts.append(combined_item)

        for text in context_texts:
            for ak in art_and_prints_keywords:
                if ak in text:
                    reason = f"Auction lot contains art, print, painting, or decorative collectible keyword '{ak}' (user preference: exclude subjective art & prints)."
                    logger.info(f"Alert filter skipped auction {auction.auction_id}: {reason}")
                    return False, reason

        # 4. Exclude Anomaly Valuations (Unrealistic / Hallucinated ROIs & Outliers)
        val = auction.valuation
        if val:
            if val.roi > 2000.0 or (val.expected_net_profit > 100000.0 and val.expected_bid_price < 1000.0):
                reason = f"Auction valuation flagged as unrealistic anomaly (ROI: {val.roi:.0f}%, ENP: {val.expected_net_profit:,.0f}€, EBP: {val.expected_bid_price:,.2f}€)."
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
