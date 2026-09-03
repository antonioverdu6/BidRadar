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

        if chosen_provider == "ollama":
            chain = FallbackChainExtractor()
            chain.add_extractor(OllamaExtractor())
            try:
                chain.add_extractor(GeminiExtractor())
            except ValueError as e:
                logger.debug(f"GeminiExtractor not queued: {e}")
            try:
                chain.add_extractor(GroqExtractor())
            except ValueError as e:
                logger.debug(f"GroqExtractor not queued: {e}")
            chain.add_extractor(HeuristicExtractor())
            return chain

        if chosen_provider == "gemini":
            try:
                return GeminiExtractor()
            except ValueError as e:
                logger.warning(f"GeminiExtractor disabled ({e}). Falling back to HeuristicExtractor.")
                return HeuristicExtractor()

        if chosen_provider in ["chain", "fallback", "default"]:
            chain = FallbackChainExtractor()

            # Step 1: Ollama Local/Cloud SLM Engine (0 API cost, Qwen 2.5 7B)
            try:
                import httpx
                host = (getattr(config, "OLLAMA_HOST", None) or os.getenv("OLLAMA_HOST") or "http://localhost:11434").rstrip("/")
                ping_url = f"{host.rstrip('/v1')}/api/tags"
                with httpx.Client(timeout=1.0) as client:
                    if client.get(ping_url).status_code == 200:
                        chain.add_extractor(OllamaExtractor())
            except Exception as e:
                logger.debug(f"Ollama server ping check skipped: {e}")

            # Step 2: Gemini Cloud LLM (Google GenAI gemini-3.6-flash)
            try:
                chain.add_extractor(GeminiExtractor())
            except ValueError as e:
                logger.debug(f"GeminiExtractor not queued into fallback chain: {e}")

            # Step 3: Groq Cloud API (llama-3.3-70b-versatile, ~500 tok/sec, 0€)
            try:
                chain.add_extractor(GroqExtractor())
            except ValueError as e:
                logger.debug(f"GroqExtractor not queued into fallback chain: {e}")

            # Step 4: Heuristic Multi-Item Engine (Deterministic Regex, 0 tokens, safety net)
            chain.add_extractor(HeuristicExtractor())

            return chain

        logger.warning(f"Unknown EXTRACTOR_PROVIDER '{chosen_provider}'. Defaulting to HeuristicExtractor.")
        return HeuristicExtractor()
