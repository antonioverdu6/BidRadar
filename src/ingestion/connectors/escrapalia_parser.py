import logging
from datetime import datetime
from typing import Any, Dict, List, Optional

logger = logging.getLogger(__name__)

class EscrapaliaParser:
    """Parser for normalizing Escrapalia REST API JSON payloads into auction contracts."""

    EXCLUDED_CATEGORIES = {
        "inmuebles", "terrenos", "naves-industriales", "locales", "garajes", "trasteros",
        "arte", "pintura", "pinturas", "cuadro", "cuadros", "escultura", "esculturas", "obras-de-arte", "elementos-singulares"
    }

    @classmethod
    def is_tangible_movable_lot(cls, batch: Dict[str, Any]) -> bool:
        """Determines if a lot is a tangible movable asset (excluding real estate)."""
        if batch.get("estate", False):
            return False

        cat_hash = str(batch.get("categoryHash", "")).lower()
        cat_name = str(batch.get("categoryName", "")).lower()

        for excluded in cls.EXCLUDED_CATEGORIES:
            if excluded in cat_hash or excluded in cat_name:
                return False

        return True

    @classmethod
    def parse_batch_summary(cls, batch: Dict[str, Any]) -> Dict[str, Any]:
        """Extracts essential summary data from a batch listing item."""
        batch_id = str(batch.get("id", ""))
        hash_str = str(batch.get("hash", ""))
        
        return {
            "auction_id": f"ESCRAPALIA-{batch_id}",
            "raw_id": batch_id,
            "hash": hash_str,
            "title": str(batch.get("name", "")),
            "category_name": str(batch.get("categoryName", "")),
            "url": f"https://www.escrapalia.com/es/lote/{hash_str}" if hash_str else f"https://www.escrapalia.com/es/lote/{batch_id}",
            "end_date": cls._parse_iso_date(batch.get("endDate")),
            "current_price": float(batch.get("lastBid") or 0.0),
            "is_active": bool(batch.get("isAuctionActive", True))
        }

    @classmethod
    def parse_batch_detail(cls, detail: Dict[str, Any]) -> Dict[str, Any]:
        """Normalizes full lot detail into a standardized dictionary for Auction model instantiation."""
        batch_id = str(detail.get("id", ""))
        hash_str = str(detail.get("hash", ""))

        from src.utils.text_cleaner import clean_html_text
        title = clean_html_text(str(detail.get("name", "")), max_length=200)
        desc = clean_html_text(str(detail.get("description", "")), max_length=1500)
        specs = clean_html_text(str(detail.get("specifications", "")), max_length=1000)

        if title.lower() in desc.lower():
            combined_description = desc
        else:
            combined_description = f"{title}\n\n{desc}" if desc else title

        if specs and specs.strip() and specs not in combined_description:
            combined_description += f"\n\nEspecificaciones: {specs}"

        valuation = float(detail.get("appraisedValue") or detail.get("retailPrice") or 0.0)
        initial_bid = float(detail.get("initialBid") or detail.get("lastBid") or 0.0)
        deposit = float(detail.get("depositValue") or 0.0)

        return {
            "auction_id": f"ESCRAPALIA-{batch_id}",
            "url": f"https://www.escrapalia.com/es/lote/{hash_str}" if hash_str else f"https://www.escrapalia.com/es/lote/{batch_id}",
            "status": "Active" if detail.get("isAuctionActive", True) else "Closed",
            "start_date": cls._parse_iso_date(detail.get("startDate")),
            "end_date": cls._parse_iso_date(detail.get("endDate")),
            "valuation_amount": valuation,
            "claim_amount": 0.0,
            "minimum_bid": initial_bid,
            "deposit_amount": deposit,
            "raw_description": combined_description,
            "location_city": detail.get("location", {}).get("city") if isinstance(detail.get("location"), dict) else None,
            "location_province": detail.get("location", {}).get("province") if isinstance(detail.get("location"), dict) else None
        }

    @staticmethod
    def _parse_iso_date(date_str: Optional[str]) -> Optional[datetime]:
        """Parses ISO date string into python datetime."""
        if not date_str:
            return None
        try:
            return datetime.fromisoformat(date_str.replace("Z", "+00:00"))
        except Exception:
            return None
