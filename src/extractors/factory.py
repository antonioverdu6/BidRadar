import os
import logging
from typing import List, Optional
from src.extractors.base_extractor import BaseExtractor
from src.extractors.groq import GroqExtractor
from src.extractors.heuristic import HeuristicExtractor
from src.extractors.local_ollama import OllamaExtractor
from src.extractors.gemini import GeminiExtractor
from src.core.models import ItemDetails, PdfAnalysis
from src.core.config import config

logger = logging.getLogger(__name__)

class FallbackChainExtractor(BaseExtractor):
    """Hierarchical chain extractor that attempts primary local/cloud free providers before falling back."""

    def __init__(self, extractors: Optional[List[BaseExtractor]] = None):
        self.extractors = extractors or []

    def add_extractor(self, extractor: BaseExtractor) -> None:
        self.extractors.append(extractor)

    def extract_items(self, raw_text: str) -> List[ItemDetails]:
        if not raw_text or not raw_text.strip():
            return []

        for i, extractor in enumerate(self.extractors):
            extractor_name = extractor.__class__.__name__
            try:
                logger.info(f"FallbackChain: Trying step {i+1}/{len(self.extractors)} ({extractor_name})...")
                items = extractor.extract_items(raw_text)
                if items:
                    logger.info(f"FallbackChain: Strategy '{extractor_name}' succeeded with {len(items)} item(s).")
                    return items
                logger.warning(f"FallbackChain: Strategy '{extractor_name}' returned 0 items. Proceeding to next.")
            except Exception as e:
                logger.warning(f"FallbackChain: Strategy '{extractor_name}' failed: {e}. Proceeding to next fallback.")

        logger.error("FallbackChain: All extractors in the fallback chain failed or returned 0 items.")
        return []

    def analyze_pdf_text(self, pdf_text: str) -> Optional[PdfAnalysis]:
        if not pdf_text or not pdf_text.strip():
            return None

        for extractor in self.extractors:
            try:
                analysis = extractor.analyze_pdf_text(pdf_text)
                if analysis:
                    return analysis
            except Exception as e:
                logger.warning(f"FallbackChain: PDF analysis failed for {extractor.__class__.__name__}: {e}")
        return None


class ExtractorFactory:
    """Factory for instantiating pipeline asset extractors based on configuration."""

    @staticmethod
    def get_extractor(provider: Optional[str] = None) -> BaseExtractor:
        chosen_provider = (provider or getattr(config, "EXTRACTOR_PROVIDER", None) or os.getenv("EXTRACTOR_PROVIDER", "chain")).lower()
        logger.info(f"ExtractorFactory building extractor for provider '{chosen_provider}'.")

        if chosen_provider == "groq":
            try:
                return GroqExtractor()
            except ValueError as e:
                logger.warning(f"GroqExtractor disabled ({e}). Falling back to HeuristicExtractor.")
                return HeuristicExtractor()

        if chosen_provider == "heuristic":
            return HeuristicExtractor()

        if chosen_provider in ["chain", "fallback", "default", "local", "ollama"]:
            chain = FallbackChainExtractor()

            # Step 1: Ollama Local SLM Engine (100% local, 0 API cost)
            try:
                import httpx
                host = (getattr(config, "OLLAMA_HOST", None) or os.getenv("OLLAMA_HOST") or "http://localhost:11434").rstrip("/")
                ping_url = f"{host.rstrip('/v1')}/api/tags"
                with httpx.Client(timeout=1.0) as client:
                    if client.get(ping_url).status_code == 200:
                        chain.add_extractor(OllamaExtractor())
                        logger.info("Queued Ollama local extractor into active pipeline.")
            except Exception as e:
                logger.debug(f"Ollama local server ping check skipped: {e}")

            # Step 2: Heuristic Multi-Item Engine (Deterministic Regex, 0 tokens, safety net, 100% local)
            chain.add_extractor(HeuristicExtractor())
            return chain

        if chosen_provider == "gemini":
            logger.warning("Gemini cloud provider requested. Note: Cloud LLM APIs are deprecated in favor of local extraction.")
            try:
                return GeminiExtractor()
            except ValueError as e:
                logger.warning(f"GeminiExtractor disabled ({e}). Falling back to HeuristicExtractor.")
                return HeuristicExtractor()

        logger.warning(f"Unknown EXTRACTOR_PROVIDER '{chosen_provider}'. Defaulting to HeuristicExtractor.")
        return HeuristicExtractor()
