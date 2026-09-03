import os
import time
import logging
import httpx
from selectolax.lexbor import LexborHTMLParser
from typing import List, Optional
from pydantic import BaseModel, Field
from google import genai
from google.genai import types

from src.core.config import config
from src.core.models import Auction, ItemDetails, HandlingCategory
from src.valuation.appraiser import Appraiser
from src.valuation.price_cache import PriceCache

logger = logging.getLogger(__name__)

class MarketPriceEstimate(BaseModel):
    brand_model: str = Field(..., description="Brand and model evaluated")
    estimated_market_value: float = Field(0.0, description="Estimated median second-hand market value per unit in Euros")
    market_price_min: float = Field(0.0, description="Estimated lower-bound second-hand market price in Euros")
    market_price_max: float = Field(0.0, description="Estimated upper-bound second-hand market price in Euros")
    fast_sale_price: float = Field(0.0, description="Estimated price for 7-day fast liquidation in Euros")
    b2b_wholesale_price: float = Field(0.0, description="Estimated B2B bulk wholesale price in Euros")
    confidence_score: str = Field("MEDIUM", description="Confidence level (HIGH, MEDIUM, LOW)")
    live_snippets_count: int = Field(0, description="Number of live web search snippets retrieved")
    pricing_rationale: str = Field("", description="Justification and secondary market benchmarks used")
    recommended_sales_channel: str = Field("Wallapop", description="Primary sales channel (e.g. Wallapop, eBay, Milanuncios, BackMarket, B2B Liquidator)")

class MarketPricer:
    """Engine for estimating second-hand market re-sale values across Spanish & European recommerce channels."""

    def __init__(self, model_name: str = "gemini-3.6-flash"):
        raw_key = config.GOOGLE_API_KEY or config.GEMINI_API_KEY or os.getenv("GOOGLE_API_KEY") or os.getenv("GEMINI_API_KEY")
        if not raw_key or not raw_key.strip() or "TU_API_KEY" in raw_key or "YOUR_API_KEY" in raw_key or "AQU" in raw_key:
            raise ValueError("GOOGLE_API_KEY or GEMINI_API_KEY must be configured with a valid API key.")
        
        import re
        api_key = re.sub(r"[^\x00-\x7F]+", "", raw_key).strip("\"' \t\n\r")
        if not api_key:
            raise ValueError("Valid ASCII GOOGLE_API_KEY or GEMINI_API_KEY must be configured.")
        self.client = genai.Client(api_key=api_key)
        self.model_name = model_name
        self.cache = PriceCache()
        logger.info(f"Initialized European MarketPricer engine with model '{model_name}' & PriceCache integration.")

    def _fetch_live_web_snippets(self, query: str) -> List[str]:
        """Fetches live search snippets from real active listings on Wallapop, Milanuncios, eBay, and BackMarket via DuckDuckGo."""
        url = f"https://html.duckduckgo.com/html/?q={query.replace(' ', '+')}+precio+segunda+mano+wallapop+ebay+milanuncios"
        headers = {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36"
        }
        try:
            with httpx.Client(timeout=10, follow_redirects=True) as client:
                r = client.get(url, headers=headers)
                if r.status_code == 200:
                    parser = LexborHTMLParser(r.text)
                    snippets = [n.text().strip() for n in parser.css(".result__snippet") if n.text().strip()]
                    return snippets[:6]
        except Exception as e:
            logger.warning(f"Live web search snippet retrieval failed for query '{query}': {e}")
        return []

    def estimate_market_price(self, item: ItemDetails) -> MarketPriceEstimate:
        """Estimates realistic second-hand re-sale prices combining PriceCache lookup, live web search & LLM synthesis."""
        # 1. PriceCache Lookup (0 Tokens)
        cache = getattr(self, "cache", None)
        if cache:
            cached_data = cache.get(item.brand, item.model, item.category)
            if cached_data:
                return MarketPriceEstimate(
                    brand_model=cached_data.get("brand_model", f"{item.brand or ''} {item.model or ''}"),
                    estimated_market_value=cached_data.get("estimated_market_value", 0.0),
                    market_price_min=cached_data.get("market_price_min", 0.0),
                    market_price_max=cached_data.get("market_price_max", 0.0),
                    fast_sale_price=cached_data.get("fast_sale_price", cached_data.get("market_price_min", 0.0)),
                    b2b_wholesale_price=cached_data.get("b2b_wholesale_price", cached_data.get("market_price_min", 0.0) * 0.8),
                    confidence_score=cached_data.get("confidence_score", "HIGH"),
                    live_snippets_count=0,
                    pricing_rationale="Cached price from local price database (0 Tokens)",
                    recommended_sales_channel=cached_data.get("recommended_sales_channel", "Wallapop")
                )

        query_str = f"{item.brand or ''} {item.model or ''} {item.category or ''}".strip()
        snippets = self._fetch_live_web_snippets(query_str)
        snippets_text = "\n".join([f"- {s}" for s in snippets]) if snippets else "No live snippets retrieved."

        prompt = f"""
        Act as an expert second-hand recommerce appraiser across Spanish and European channels (Wallapop, Milanuncios, eBay, BackMarket, AutoScout24, troc, Surplex).
        Evaluate the real second-hand market value for the following item extracted from an auction lot.

        Item Details:
        - Category: {item.category or 'General'}
        - Brand: {item.brand or 'Unknown'}
        - Model: {item.model or 'Unknown'}
        - Specs: {item.specifications or 'N/A'}
        - Year/Age: {item.year_or_age or 'N/A'}
        - Condition: {item.condition}
        - Handling Logistics: {item.handling_type.value}
        - Description: {item.description}

        Live Web Search Snippets Retrieved Right Now from Secondary Markets:
        {snippets_text}

        Guidelines:
        - estimated_market_value: Median second-hand re-sale price in Euros per unit in Spain/EU.
        - market_price_min: Lower-bound fast sale price in Euros per unit.
        - market_price_max: Upper-bound retail listing price in Euros per unit.
        - fast_sale_price: Estimated price for a quick 7-day liquidation (usually ~85% of median market value).
        - b2b_wholesale_price: Estimated price for selling in bulk to B2B liquidators (~60-70% of median market value).
        - confidence_score: "HIGH" for standard consumer items/tools, "MEDIUM" for vehicles/industrial machinery, "LOW" for rare/custom items.
        - pricing_rationale: 1-2 sentence concise justification referencing web search prices or recommerce benchmark averages.
        - recommended_sales_channel: Best channel ("Wallapop", "eBay", "Milanuncios", "BackMarket", "AutoScout24", "B2B Liquidator").
        """

        max_retries = 3
        for attempt in range(1, max_retries + 1):
            try:
                response = self.client.models.generate_content(
                    model=self.model_name,
                    contents=prompt,
                    config=types.GenerateContentConfig(
                        response_mime_type="application/json",
                        response_schema=MarketPriceEstimate,
                        temperature=0.1,
                    )
                )
                if response.parsed and isinstance(response.parsed, MarketPriceEstimate):
                    response.parsed.live_snippets_count = len(snippets)
                    # Cache the new estimation for future 0-token lookups
                    self.cache.set(
                        item.brand, item.model, item.category,
                        {
                            "brand_model": response.parsed.brand_model,
                            "estimated_market_value": response.parsed.estimated_market_value,
                            "market_price_min": response.parsed.market_price_min,
                            "market_price_max": response.parsed.market_price_max,
                            "fast_sale_price": response.parsed.fast_sale_price,
                            "b2b_wholesale_price": response.parsed.b2b_wholesale_price,
                            "confidence_score": response.parsed.confidence_score,
                            "recommended_sales_channel": response.parsed.recommended_sales_channel
                        }
                    )
                    logger.info(f"MarketPricer estimated {response.parsed.brand_model}: {response.parsed.estimated_market_value:.2f} EUR (Channel: {response.parsed.recommended_sales_channel}).")
                    return response.parsed
            except Exception as e:
                logger.warning(f"MarketPricer API call attempt {attempt}/{max_retries} failed: {e}")
                if attempt < max_retries:
                    sleep_time = 15 if "429" in str(e) or "RESOURCE_EXHAUSTED" in str(e) else 5 * attempt
                    time.sleep(sleep_time)
                else:
                    logger.error(f"All {max_retries} attempts failed in MarketPricer.estimate_market_price: {e}")

        return MarketPriceEstimate(
            brand_model=query_str,
            estimated_market_value=0.0,
            market_price_min=0.0,
            market_price_max=0.0,
            fast_sale_price=0.0,
            b2b_wholesale_price=0.0,
            confidence_score="LOW",
            live_snippets_count=len(snippets),
            pricing_rationale="Fallback default estimate",
            recommended_sales_channel="Wallapop"
        )

    def enrich_auction_items(self, auction: Auction) -> Auction:
        """Enriches all lot items with real market prices and re-calculates auction financial appraisal."""
        if not auction.items:
            logger.warning(f"Auction {auction.auction_id} has no items to enrich.")
            return auction

        logger.info(f"MarketPricer enriching {len(auction.items)} item(s) for auction {auction.auction_id}...")
        for idx, item in enumerate(auction.items):
            if idx > 0:
                time.sleep(1.5)
            estimate = self.estimate_market_price(item)
            item.estimated_market_value = estimate.estimated_market_value
            item.market_price_min = estimate.market_price_min
            item.market_price_max = estimate.market_price_max

        auction.valuation = Appraiser.appraise(auction)
        return auction
