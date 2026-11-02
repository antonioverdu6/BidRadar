import os
import json
import logging
import httpx
from typing import List, Optional
from src.extractors.base_extractor import BaseExtractor
from src.extractors.gemini import ItemDetailsList
from src.core.models import ItemDetails, PdfAnalysis
from src.core.config import config

logger = logging.getLogger(__name__)

def _clean_json_str(raw: str) -> str:
    cleaned = raw.strip()
    if cleaned.startswith("```"):
        lines = cleaned.splitlines()
        if lines[0].startswith("```"):
            lines = lines[1:]
        if lines and lines[-1].startswith("```"):
            lines = lines[:-1]
        cleaned = "\n".join(lines).strip()
    return cleaned

class GroqExtractor(BaseExtractor):
    """Cloud-Native LLM Extractor using Groq API (0€ Free Tier, groq/compound-mini, ~500 tok/sec)."""

    def __init__(
        self,
        api_key: Optional[str] = None,
        model_name: Optional[str] = None,
        timeout: float = 30.0
    ):
        self.api_key = api_key or os.getenv("GROQ_API_KEY") or config.GROQ_API_KEY
        if not self.api_key or not self.api_key.strip() or "YOUR_GROQ_API_KEY" in self.api_key or "TU_GROQ" in self.api_key or "AQU" in self.api_key:
            raise ValueError("GROQ_API_KEY must be set in the environment.")

        self.model_name = model_name or os.getenv("GROQ_MODEL") or getattr(config, "GROQ_MODEL", None) or "llama-3.3-70b-versatile"
        if "qwen3.6" in self.model_name:
            self.model_name = "llama-3.3-70b-versatile"
        self.base_url = "https://api.groq.com/openai/v1"
        self.timeout = timeout
        logger.info(f"Initialized GroqExtractor with model '{self.model_name}'.")

    def extract_items(self, raw_text: str) -> List[ItemDetails]:
        if not raw_text or not raw_text.strip():
            logger.warning("Empty raw text provided to GroqExtractor.")
            return []

        prompt = f"""
        Analyze the following text describing movable assets from an official Spanish BOE auction (including judicial edicts and perito reports).
        Extract all distinct items contained in the lot into a JSON object matching this schema:
        {{
          "items": [
            {{
              "category": "Broad category (Electronics, Vehicles, Tools, Furniture, Commercial Stock, Machinery)",
              "brand": "Brand name (e.g. Apple, HP, Bosch, SEAT) or null",
              "model": "Specific model or null",
              "specifications": "Technical specs or null",
              "year_or_age": "Year or age or null",
              "description": "Concise summary description",
              "quantity": 1,
              "condition": "New/Used/Broken/Unknown",
              "estimated_market_value": 0.0,
              "market_price_min": 0.0,
              "market_price_max": 0.0,
              "liquidity": "HIGH/MEDIUM/LOW",
              "handling_type": "MANAGEABLE/BULK_WAREHOUSE"
            }}
          ]
        }}

        Auction Text:
        {raw_text}
        """

        url = f"{self.base_url}/chat/completions"
        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json"
        }
        payload = {
            "model": self.model_name,
            "messages": [
                {"role": "system", "content": "You are an expert legal asset valuation & NLP extraction assistant. Respond strictly with valid JSON."},
                {"role": "user", "content": prompt}
            ],
            "response_format": {"type": "json_object"},
            "temperature": 0.1,
            "max_tokens": 600
        }

        try:
            with httpx.Client(timeout=self.timeout) as client:
                response = client.post(url, headers=headers, json=payload)
                response.raise_for_status()
                data = response.json()
                content = data["choices"][0]["message"]["content"]
                clean_content = _clean_json_str(content)
                parsed_json = json.loads(clean_content)
                item_list = ItemDetailsList.model_validate(parsed_json)
                logger.info(f"GroqExtractor successfully extracted {len(item_list.items)} item(s).")
                return item_list.items

        except Exception as e:
            logger.warning(f"GroqExtractor API call failed: {e}")
            raise RuntimeError(f"Groq Cloud extraction failed: {e}") from e

    def analyze_pdf_text(self, pdf_text: str) -> Optional[PdfAnalysis]:
        if not pdf_text or not pdf_text.strip():
            return None

        prompt = f"""
        Analyze the following text extracted from official judicial PDF documents (perito valuation reports or edicts).
        Extract quantitative insights, appraiser valuations, defects, and risk factors in JSON matching this schema:
        {{
          "document_type": "Pericial Valuation Report / Judicial Edict",
          "appraiser_valuation_amount": 0.0,
          "asset_condition_score": "EXCELLENT/GOOD/FAIR/POOR/DEFECTIVE",
          "operational_status": "Operational / Requires Repairs / Non-Operational",
          "identified_defects_and_liabilities": ["list of defects or liabilities"],
          "key_risk_factors": ["list of key risk factors"],
          "quantitative_metrics": [],
          "executive_summary": "Concise quantitative summary"
        }}

        PDF Text:
        {pdf_text}
        """

        url = f"{self.base_url}/chat/completions"
        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json"
        }
        payload = {
            "model": self.model_name,
            "messages": [
                {"role": "system", "content": "You are a judicial appraisal PDF analysis expert. Respond strictly with valid JSON."},
                {"role": "user", "content": prompt}
            ],
            "response_format": {"type": "json_object"},
            "temperature": 0.1,
            "max_tokens": 600
        }

        try:
            with httpx.Client(timeout=self.timeout) as client:
                response = client.post(url, headers=headers, json=payload)
                response.raise_for_status()
                data = response.json()
                content = data["choices"][0]["message"]["content"]
                clean_content = _clean_json_str(content)
                parsed_json = json.loads(clean_content)
                analysis = PdfAnalysis.model_validate(parsed_json)
                logger.info(f"GroqExtractor successfully analyzed PDF report ({analysis.document_type}).")
                return analysis

        except Exception as e:
            logger.warning(f"GroqExtractor PDF analysis failed: {e}")
            return None
