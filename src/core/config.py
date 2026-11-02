import os
from pathlib import Path
from typing import Optional
from dotenv import load_dotenv

load_dotenv()

class Config:
    GOOGLE_API_KEY: Optional[str] = os.getenv("GOOGLE_API_KEY")
    GEMINI_API_KEY: Optional[str] = os.getenv("GEMINI_API_KEY")
    TELEGRAM_BOT_TOKEN: Optional[str] = os.getenv("TELEGRAM_BOT_TOKEN")
    TELEGRAM_CHAT_ID: Optional[str] = os.getenv("TELEGRAM_CHAT_ID")
    STORAGE_DIR: Path = Path("storage/auctions")
    BOE_BASE_URL: str = "https://subastas.boe.es"

    # Google Cloud Platform (GCS) Persistence
    GCS_BUCKET_NAME: Optional[str] = os.getenv("GCS_BUCKET_NAME")
    GCS_DB_BLOB_NAME: str = os.getenv("GCS_DB_BLOB_NAME", "auctions_tracker.db")
    
    # LLM & Extraction Engine Settings
    GEMINI_MODEL: str = os.getenv("GEMINI_MODEL", "gemini-2.0-flash")
    GROQ_API_KEY: Optional[str] = os.getenv("GROQ_API_KEY")
    GROQ_MODEL: str = os.getenv("GROQ_MODEL", "qwen/qwen3.6-27b")
    EXTRACTOR_PROVIDER: str = os.getenv("EXTRACTOR_PROVIDER", "chain")
    OLLAMA_HOST: str = os.getenv("OLLAMA_HOST", "http://localhost:11434/v1")
    OLLAMA_MODEL: str = os.getenv("OLLAMA_MODEL", "qwen2.5:latest")
    
    # User location for local transport & geofenced logistics cost scaling
    USER_LOCATION: str = os.getenv("USER_LOCATION", "Madrid")

    # High-turnover VIP Watchlist Target Brands
    TARGET_BRANDS: list[str] = [
        "apple", "lenovo", "dell", "hp", "bosch", "fluke", 
        "kärcher", "makita", "caterpillar", "toyota", "sony", "samsung"
    ]
    
    # Target Subcategories
    # 7: Mobiliario | 6: Utensilios y herramientas | 5: Maquinaria | 2: Instalaciones
    # 8: Mercaderías (Stock) | 17: Joyas/Arte | 99: Otros bienes y derechos (Ropa, stocks)
    TARGET_SUBCATEGORIES: list[str] = ["7", "6", "5", "2", "8", "17", "99"]
    MAX_SEARCH_PAGES: int = 20

    # Valuation defaults (from Documentation/valuation_strategy.md)
    DEFAULT_TRANSACTION_COST_PCT: float = 0.10
    LOGISTICS_COSTS = {
        "HIGH": 20.0,
        "MEDIUM": 100.0,
        "LOW": 350.0
    }
    
    # Thresholds
    GOLD_ROI_THRESHOLD: float = 50.0
    GOLD_MIN_PROFIT: float = 500.0
    SILVER_ROI_THRESHOLD: float = 30.0
    SILVER_MIN_PROFIT: float = 200.0

    # User Alert Preferences & Filter Criteria (Optional)
    ALERT_MAX_BID: Optional[float] = float(os.getenv("ALERT_MAX_BID")) if os.getenv("ALERT_MAX_BID") else None
    ALERT_ALLOWED_CATEGORIES: list[str] = [c.strip() for c in os.getenv("ALERT_ALLOWED_CATEGORIES", "").split(",") if c.strip()]

config = Config()
