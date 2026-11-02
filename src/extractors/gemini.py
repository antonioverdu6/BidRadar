import os
import logging
from typing import List, Optional, Dict, Any
from google import genai
from google.genai import types
from google.genai.errors import APIError
from pydantic import BaseModel, Field

from src.extractors.base_extractor import BaseExtractor
from src.core.models import ItemDetails, LiquidityCategory, PdfAnalysis
from src.core.config import config

logger = logging.getLogger(__name__)

class ItemDetailsList(BaseModel):
    items: List[ItemDetails] = Field(
        default_factory=list,
        description="List of structured items extracted from the auction lot"
    )

class GeminiExtractor(BaseExtractor):
    def __init__(self, model_name: Optional[str] = None):
        raw_key = os.getenv("GOOGLE_API_KEY") or os.getenv("GEMINI_API_KEY") or config.GOOGLE_API_KEY or config.GEMINI_API_KEY
        if not raw_key or not raw_key.strip() or "TU_API_KEY" in raw_key or "YOUR_API_KEY" in raw_key or "AQU" in raw_key:
            raw_key = os.getenv("GOOGLE_API_KEY", "")
        
        if not raw_key or not raw_key.strip():
            raise ValueError("GOOGLE_API_KEY or GEMINI_API_KEY must be set to a valid API key in the environment.")
        
        import re
        api_key = re.sub(r"[^\x00-\x7F]+", "", raw_key).strip("\"' \t\n\r")
        if not api_key:
            raise ValueError("Valid ASCII GOOGLE_API_KEY or GEMINI_API_KEY must be set in the environment.")

        self.model_name = model_name or getattr(config, "GEMINI_MODEL", None) or os.getenv("GEMINI_MODEL") or "gemini-2.0-flash"
        self.client = genai.Client(api_key=api_key)
        logger.info(f"Initialized GeminiExtractor with model '{self.model_name}'.")

    def extract_items(self, raw_text: str) -> List[ItemDetails]:
        if not raw_text or not raw_text.strip():
            logger.warning("Empty raw text provided to GeminiExtractor.")
            return []

        prompt = f"""
        Analyze the following text describing movable assets from an official Spanish BOE auction (including judicial edicts and appraisal documents).
        Extract all distinct items contained in the auction lot with maximum technical detail for market valuation.

        Guidelines:
        - category: Broad category (e.g., Electronics, Vehicles, Tools, Furniture, Commercial Stock) or null.
        - brand: Brand of the item (e.g., Apple, HP, Bosch, Lenovo, SEAT) or null if unmentioned.
        - model: Specific model or version string or null if unmentioned.
        - specifications: Technical specs (e.g., Intel i7 16GB RAM 512GB SSD, 2.0 TDI 150CV, 3-phase 380V) or null.
        - year_or_age: Manufacturing year or estimated age (e.g., 2021, 3 years old) or null.
        - description: Concise summary description of the item.
        - quantity: Number of identical units in the lot (integer, minimum 1).
        - condition: Physical state (e.g., New, Used, Broken, Unknown).
        - estimated_market_value: Estimated median second-hand market value per unit in Euros (0.0 if unknown).
        - market_price_min: Estimated lower-bound second-hand market price per unit in Euros (0.0 if unknown).
        - market_price_max: Estimated upper-bound second-hand market price per unit in Euros (0.0 if unknown).
        - liquidity: Liquidity category based on market re-sale speed:
          - HIGH: Consumer electronics, smartphones, laptops.
          - MEDIUM: Tools, commercial equipment, textiles, motor vehicles.
          - LOW: Office furniture, heavy machinery, specialized industrial assets.
        - handling_type: Logistics requirement based on physical storage/transport:
          - MANAGEABLE: Laptops, smartphones, small tools, compact items that easily fit in a standard home/car trunk without needing a warehouse.
          - BULK_WAREHOUSE: Voluminous items (e.g., 10 air conditioners, 20 office desks, industrial machinery, vehicles) that require a van, warehouse, or B2B liquidator.

        Auction Text:
        {raw_text}
        """

        import time
        max_retries = 3
        for attempt in range(1, max_retries + 1):
            try:
                response = self.client.models.generate_content(
                    model=self.model_name,
                    contents=prompt,
                    config=types.GenerateContentConfig(
                        response_mime_type="application/json",
                        response_schema=ItemDetailsList,
                        temperature=0.1,
                    )
                )

                if response.parsed and isinstance(response.parsed, ItemDetailsList):
                    logger.info(f"GeminiExtractor successfully extracted {len(response.parsed.items)} item(s).")
                    return response.parsed.items
                
                logger.warning("Gemini response could not be parsed into ItemDetailsList.")
                return []

            except Exception as e:
                logger.warning(f"Gemini API call attempt {attempt}/{max_retries} failed: {e}")
                if attempt < max_retries:
                    sleep_time = 15 if "429" in str(e) or "RESOURCE_EXHAUSTED" in str(e) else 3 * attempt
                    time.sleep(sleep_time)
                else:
                    logger.error(f"All {max_retries} attempts failed in GeminiExtractor.extract_items: {e}")
                    raise RuntimeError(f"Gemini Cloud extraction failed: {e}") from e

    def analyze_pdf_text(self, pdf_text: str) -> Optional["PdfAnalysis"]:
        """Performs quantitative risk, valuation, and defect analysis on text extracted from PDF edicts/perito reports."""
        from src.core.models import PdfAnalysis

        if not pdf_text or not pdf_text.strip():
            return None

        prompt = f"""
        Analyze the following text extracted from official judicial PDF documents (perito valuation reports, edicts, or ORGA tender conditions).
        Extract structured quantitative insights, valuation figures, risks, and identified defects.

        Guidelines:
        - document_type: Primary classification of the PDF document (e.g., "Pericial Valuation Report", "Judicial Edict", "Tender Conditions").
        - appraiser_valuation_amount: Official valuation amount stated by the court appraiser in Euros (0.0 if unmentioned).
        - asset_condition_score: Overall physical state ("EXCELLENT", "GOOD", "FAIR", "POOR", "DEFECTIVE").
        - operational_status: Operational state ("Operational", "Requires Repairs", "Non-Operational").
        - identified_defects_and_liabilities: List of specific damages, missing parts, or legal liabilities explicitly mentioned in the PDF.
        - key_risk_factors: Identified financial, transport, or legal risks.
        - quantitative_metrics: Key numerical metrics extracted as key-value pairs (e.g. {{"hours_used": 5751, "length_m": 23.2, "year": 1981, "engine_hp": 245}}).
        - executive_summary: Concise 2-3 sentence quantitative summary of the perito appraisal report.

        PDF Text:
        {pdf_text}
        """

        import time
        max_retries = 3
        for attempt in range(1, max_retries + 1):
            try:
                response = self.client.models.generate_content(
                    model=self.model_name,
                    contents=prompt,
                    config=types.GenerateContentConfig(
                        response_mime_type="application/json",
                        response_schema=PdfAnalysis,
                        temperature=0.1,
                    )
                )

                if response.parsed and isinstance(response.parsed, PdfAnalysis):
                    logger.info(f"GeminiExtractor successfully analyzed PDF text (Type: {response.parsed.document_type}).")
                    return response.parsed

                logger.warning("Gemini response could not be parsed into PdfAnalysis schema.")
                return None
            except Exception as e:
                logger.warning(f"Gemini API call attempt {attempt}/{max_retries} failed: {e}")
                if attempt < max_retries:
                    time.sleep(2 * attempt)
                else:
                    logger.error(f"All {max_retries} attempts failed in GeminiExtractor.analyze_pdf_text: {e}", exc_info=True)
                    return None
