import json
import os
from pathlib import Path
from src.core.models import Auction
from src.core.config import config
from datetime import datetime
import logging
from typing import Optional
from src.storage.database import DatabaseStorage

logger = logging.getLogger(__name__)

_db = DatabaseStorage()

class Storage:
    @staticmethod
    def save_auction(auction: Auction):
        """Saves an auction object to SQLite database and JSON file backup."""
        # 1. Save to relational database
        _db.save_auction(auction)

        # 2. Backup to JSON file path: storage/auctions/YYYY/MM/ID.json
        now = datetime.now()
        year = str(now.year)
        month = f"{now.month:02d}"
        
        target_dir = config.STORAGE_DIR / year / month
        target_dir.mkdir(parents=True, exist_ok=True)
        
        file_path = target_dir / f"{auction.auction_id}.json"
        
        try:
            with open(file_path, "w", encoding="utf-8") as f:
                f.write(auction.model_dump_json(indent=4))
            logger.info(f"Auction {auction.auction_id} saved to {file_path}")
        except Exception as e:
            logger.error(f"Error saving auction {auction.auction_id}: {e}")

    @staticmethod
    def save(auction: Auction):
        """Alias for save_auction for flexible method invocation."""
        Storage.save_auction(auction)

    @staticmethod
    def exists(auction_id: str) -> bool:
        """Checks if an auction has already been processed using 0-ms SQLite query (fallback to file check)."""
        if _db.exists(auction_id):
            return True

        now = datetime.now()
        for i in range(2):
            m = (now.month - i - 1) % 12 + 1
            y = now.year if now.month - i > 0 else now.year - 1
            path = config.STORAGE_DIR / str(y) / f"{m:02d}" / f"{auction_id}.json"
            if path.exists():
                return True
        return False

    @staticmethod
    def load_auction(auction_id: str) -> Optional[Auction]:
        """Loads a stored auction by ID from SQLite DB (fallback to JSON file)."""
        loaded = _db.load_auction(auction_id)
        if loaded:
            return loaded

        for path in config.STORAGE_DIR.rglob(f"{auction_id}.json"):
            try:
                with open(path, "r", encoding="utf-8") as f:
                    data = json.load(f)
                    return Auction.model_validate(data)
            except Exception as e:
                logger.error(f"Error loading stored auction {auction_id} from {path}: {e}")
        return None

    @staticmethod
    def save_staged_auction(
        auction_id: str,
        portal_id: str,
        portal_name: str,
        url: str,
        raw_description: str,
        pdf_text_blocks: list[str],
        basic_info: dict
    ) -> bool:
        """Saves raw scraped payload to staging database (Phase 1 Staging)."""
        return _db.save_staged_auction(
            auction_id, portal_id, portal_name, url, raw_description, pdf_text_blocks, basic_info
        )

    @staticmethod
    def get_unprocessed_staged_auctions(limit: int = 500) -> list[dict]:
        """Fetches unprocessed staged payloads for Phase 2 AI batch processing."""
        return _db.get_unprocessed_staged_auctions(limit)

    @staticmethod
    def mark_staged_processed(auction_id: str) -> bool:
        """Marks a staged auction as processed in staging database."""
        return _db.mark_staged_processed(auction_id)

