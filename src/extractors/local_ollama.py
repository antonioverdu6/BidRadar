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

class OllamaExtractor(BaseExtractor):
    """Local/Cloud SLM Extractor using Ollama HTTP API (0 API cost, Qwen 2.5 7B)."""

    def __init__(
        self,
        base_url: Optional[str] = None,
        model_name: Optional[str] = None,
        timeout: float = 120.0
    ):
        raw_url = (base_url or os.getenv("OLLAMA_HOST") or getattr(config, "OLLAMA_HOST", None) or "http://localhost:11434").rstrip("/")
        self.base_url = raw_url
        self.model_name = model_name or os.getenv("OLLAMA_MODEL") or "qwen2.5:7b"
        self.timeout = timeout
        logger.info(f"Initialized OllamaExtractor targetting '{self.base_url}' with model '{self.model_name}'.")

    def extract_items(self, raw_text: str) -> List[ItemDetails]:
        if not raw_text or not raw_text.strip():
            logger.warning("Empty raw text provided to OllamaExtractor.")
            return []

        prompt = f"""
        Analyze the following text describing movable assets from an official Spanish BOE auction.
        Extract all distinct items into a JSON object matching this schema:
        {{
          "items": [
            {{
              "category": "Broad category (Electronics, Vehicles, Tools, Furniture, Commercial Stock)",
              "brand": "Brand name or null",
              "model": "Model name or null",
              "specifications": "Specs or null",
              "year_or_age": "Year/age or null",
              "description": "Short description",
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

        # 1. Attempt OpenAI-compatible /v1/chat/completions endpoint
        v1_url = f"{self.base_url}/v1/chat/completions" if not self.base_url.endswith("/v1") else f"{self.base_url}/chat/completions"
        v1_payload = {
            "model": self.model_name,
            "messages": [
                {"role": "system", "content": "You are a JSON-only legal auction asset extraction assistant. Respond with valid JSON only."},
                {"role": "user", "content": prompt}
            ],
            "response_format": {"type": "json_object"},
            "temperature": 0.1
        }

        with httpx.Client(timeout=self.timeout) as client:
            # 1. Attempt Native Ollama /api/chat endpoint (Primary)
            api_url = f"{self.base_url.rstrip('/v1')}/api/chat"
            api_payload = {
                "model": self.model_name,
                "messages": [
                    {"role": "system", "content": "You are a JSON-only legal auction asset extraction assistant. Respond with valid JSON only."},
                    {"role": "user", "content": prompt}
                ],
                "format": "json",
                "stream": False,
                "options": {"temperature": 0.1}
            }

            try:
                response = client.post(api_url, json=api_payload)
                if response.status_code == 200:
                    data = response.json()
                    content = data.get("message", {}).get("content", "")
                    parsed_json = json.loads(content)
                    item_list = ItemDetailsList.model_validate(parsed_json)
                    logger.info(f"OllamaExtractor (/api) successfully extracted {len(item_list.items)} item(s).")
                    return item_list.items
            except Exception as e:
                logger.debug(f"OllamaExtractor /api chat endpoint skipped/failed: {e}. Trying /v1/chat/completions...")

            # 2. Attempt OpenAI-compatible /v1/chat/completions endpoint (Fallback)
            v1_url = f"{self.base_url}/v1/chat/completions" if not self.base_url.endswith("/v1") else f"{self.base_url}/chat/completions"
            v1_payload = {
                "model": self.model_name,
                "messages": [
                    {"role": "system", "content": "You are a JSON-only legal auction asset extraction assistant. Respond with valid JSON only."},
                    {"role": "user", "content": prompt}
                ],
                "response_format": {"type": "json_object"},
                "temperature": 0.1
            }

            try:
                response = client.post(v1_url, json=v1_payload)
                response.raise_for_status()
                data = response.json()
                content = data["choices"][0]["message"]["content"]
                parsed_json = json.loads(content)
                item_list = ItemDetailsList.model_validate(parsed_json)
                logger.info(f"OllamaExtractor (/v1) successfully extracted {len(item_list.items)} item(s).")
                return item_list.items
            except Exception as e:
                logger.warning(f"OllamaExtractor failed on both endpoints: {e}")
                raise RuntimeError(f"Ollama local extraction failed: {e}") from e
