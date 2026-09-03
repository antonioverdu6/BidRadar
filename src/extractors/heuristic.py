import re
import logging
from typing import List, Optional
from src.extractors.base_extractor import BaseExtractor
from src.core.models import ItemDetails, LiquidityCategory, HandlingCategory, PdfAnalysis, QuantitativeMetric
from src.core.config import config

logger = logging.getLogger(__name__)

class HeuristicExtractor(BaseExtractor):
    """Deterministic, 0-token regex extractor supporting multi-item lot splitting and basic PDF fallback parsing."""

    def __init__(self):
        self.brand_patterns = [
            (r"\bapple\b", "Apple"),
            (r"\b(iphone|ipad|macbook|imac)\b", "Apple"),
            (r"\b(hp|hewlett packard)\b", "Hp"),
            (r"\bdell\b", "Dell"),
            (r"\blenovo\b", "Lenovo"),
            (r"\bthinkpad\b", "Lenovo"),
            (r"\bsamsung\b", "Samsung"),
            (r"\bsony\b", "Sony"),
            (r"\bbosch\b", "Bosch"),
            (r"\bfluke\b", "Fluke"),
            (r"\b(kärcher|karcher)\b", "Kärcher"),
            (r"\bmakita\b", "Makita"),
            (r"\b(caterpillar|cat)\b", "Caterpillar"),
            (r"\btoyota\b", "Toyota"),
            (r"\bseat\b", "Seat"),
            (r"\bvolkswagen\b|\bvw\b", "Volkswagen"),
            (r"\baudi\b", "Audi"),
            (r"\bbmw\b", "Bmw"),
            (r"\bmercedes\b", "Mercedes"),
            (r"\bpeugeot\b", "Peugeot"),
            (r"\bcitroen\b|\bcitroën\b", "Citroen"),
            (r"\brenault\b", "Renault"),
            (r"\bford\b", "Ford"),
            (r"\bnissan\b", "Nissan"),
            (r"\bsiemens\b", "Siemens"),
            (r"\bschneider\b", "Schneider")
        ]

        self.category_keywords = {
            "Real Estate": [r"finca", r"terreno", r"parcela", r"suelo", r"rústica", r"rustica", r"urbana", r"inmueble", r"vivienda", r"local", r"piso", r"garaje", r"trastero", r"land", r"plot", r"parcel", r"rustic", r"surface area", r"square meters"],
            "Electronics": [r"ordenador", r"portátil", r"laptop", r"impresora", r"servidor", r"pantalla", r"monitor", r"móvil", r"telefono", r"tablet", r"electrónica", r"pc"],
            "Vehicles": [r"vehículo", r"coche", r"furgoneta", r"camión", r"remolque", r"motocicleta", r"moto", r"turismo", r"automóvil"],
            "Machinery": [r"maquinaria", r"torno", r"fresadora", r"prensa", r"compresor", r"grupo electrógeno", r"carretilla"],
            "Furniture": [r"mobiliario", r"mesa", r"silla", r"armario", r"estantería", r"mueble", r"oficina"],
            "Tools": [r"herramienta", r"taladro", r"amoladora", r"soldadora", r"bomba", r"polipasto"],
            "Commercial Stock": [r"stock", r"mercadería", r"existencias", r"lote de prendas", r"calzado", r"ropa"]
        }

    def _extract_single_item(self, block_text: str) -> Optional[ItemDetails]:
        if not block_text or not block_text.strip():
            return None

        text_lower = block_text.lower()

        # 1. Extract Quantity
        quantity = 1
        qty_patterns = [
            r"\blote\s+de\s+(\d+)\b",
            r"\bcantidad:?\s*(\d+)\b",
            r"\b(\d+)\s*(?:unidades|uds|ud|piezas|items|ordenadores|portátiles|vehículos|coches|mesas|sillas)\b",
            r"\b(\d+)\s*x\b"
        ]
        for pat in qty_patterns:
            qty_match = re.search(pat, text_lower)
            if qty_match:
                quantity = max(1, int(qty_match.group(1)))
                break

        # 2. Extract Category & Liquidity & Handling
        category = "General Assets"
        liquidity = LiquidityCategory.MEDIUM
        handling = HandlingCategory.MANAGEABLE

        for cat, keywords in self.category_keywords.items():
            pattern = r"|".join(keywords)
            if re.search(pattern, text_lower):
                category = cat
                break

        if category in ["Electronics", "Vehicles"]:
            liquidity = LiquidityCategory.HIGH
        elif category in ["Furniture", "Machinery"]:
            liquidity = LiquidityCategory.LOW
            handling = HandlingCategory.BULK_WAREHOUSE
        elif category == "Tools":
            liquidity = LiquidityCategory.MEDIUM
            handling = HandlingCategory.MANAGEABLE
        elif category == "Commercial Stock":
            liquidity = LiquidityCategory.MEDIUM
            handling = HandlingCategory.BULK_WAREHOUSE if quantity > 10 else HandlingCategory.MANAGEABLE

        # 3. Extract Brand (Find earliest occurring brand in block)
        brand: Optional[str] = None
        earliest_pos = len(text_lower) + 1
        for pat, brand_name in self.brand_patterns:
            match = re.search(pat, text_lower)
            if match and match.start() < earliest_pos:
                earliest_pos = match.start()
                brand = brand_name

        # 4. Extract Condition
        condition = "Unknown"
        if re.search(r"\b(nuevo|sin estrenar|precintado)\b", text_lower):
            condition = "New"
        elif re.search(r"\b(averiado|roto|para piezas|mal estado|defectuoso)\b", text_lower):
            condition = "Broken"
        elif re.search(r"\b(usado|segunda mano|buen estado|usada)\b", text_lower):
            condition = "Used"

        # 5. Extract Model
        model: Optional[str] = None
        if brand:
            model_match = re.search(rf"\b{re.escape(brand.lower())}\s+([a-z0-9\-\.]{{2,20}})\b", text_lower)
            if model_match:
                model = model_match.group(1).strip().title()

        clean_desc = " ".join(block_text.split())

        return ItemDetails(
            category=category,
            brand=brand,
            model=model,
            specifications=None,
            year_or_age=None,
            description=clean_desc,
            quantity=quantity,
            condition=condition,
            estimated_market_value=0.0,
            market_price_min=0.0,
            market_price_max=0.0,
            liquidity=liquidity,
            handling_type=handling
        )

    def extract_items(self, raw_text: str) -> List[ItemDetails]:
        if not raw_text or not raw_text.strip():
            logger.warning("Empty raw text provided to HeuristicExtractor.")
            return []

        # Split raw text into sub-blocks if multiple items are listed (bullets, numbers, semicolons)
        blocks = re.split(r"(?:\n+|\s*;\s*|\s*•\s*|\b\d+[\.\-\)]\s+)", raw_text)
        items: List[ItemDetails] = []

        for block in blocks:
            cleaned = block.strip()
            if len(cleaned) > 5:
                item = self._extract_single_item(cleaned)
                if item:
                    items.append(item)

        if not items:
            single = self._extract_single_item(raw_text)
            if single:
                items.append(single)

        logger.info(f"HeuristicExtractor extracted {len(items)} item(s).")
        return items

    def analyze_pdf_text(self, pdf_text: str) -> Optional[PdfAnalysis]:
        if not pdf_text or not pdf_text.strip():
            return None

        text_lower = pdf_text.lower()

        # Extract appraiser valuation amount
        val_amount = 0.0
        val_match = re.search(r"(?:tasación|valoración|tasado en|valorado en)\s*:?\s*([\d\.\,]+)\s*(?:€|euros)", text_lower)
        if val_match:
            try:
                num_str = val_match.group(1).replace(".", "").replace(",", ".")
                val_amount = float(num_str)
            except ValueError:
                val_amount = 0.0

        # Condition & status
        condition_score = "GOOD"
        operational_status = "Operational"

        if re.search(r"\b(averiad[oa]|dañad[oa]|inoperativ[oa]|roto|mal estado)\b", text_lower):
            condition_score = "DEFECTIVE"
            operational_status = "Requires Repairs"
        elif re.search(r"\b(excelente|nuevo|perfecto estado)\b", text_lower):
            condition_score = "EXCELLENT"

        defects = []
        if condition_score == "DEFECTIVE":
            defects.append("Daños o defectos físicos explicitados en edicto/informe pericial.")

        summary = f"Análisis heurístico de PDF pericial. Valoración estimada del tasador: {val_amount:.2f}€."

        return PdfAnalysis(
            document_type="Pericial Valuation Report",
            appraiser_valuation_amount=val_amount,
            asset_condition_score=condition_score,
            operational_status=operational_status,
            identified_defects_and_liabilities=defects,
            key_risk_factors=["Revisar condiciones de entrega y estado de conservación."],
            quantitative_metrics=[QuantitativeMetric(name="appraiser_val_eur", value=val_amount, unit="EUR")],
            executive_summary=summary
        )
