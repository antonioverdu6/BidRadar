import sqlite3
import json
import os
import logging
from pathlib import Path
from typing import Optional, List, Dict, Any
from datetime import datetime
from src.core.models import Auction

logger = logging.getLogger(__name__)

class DatabaseStorage:
    """Relational SQLite database manager for auction history and instant 0-ms indexing."""

    DB_PATH = Path("storage/auctions_tracker.db")

    def __init__(self, db_path: Optional[Path] = None):
        self.db_path = db_path if db_path is not None else self.DB_PATH
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._init_db()

    def _get_connection(self) -> sqlite3.Connection:
        """Returns a connection to the SQLite database with WAL journal mode for performance."""
        conn = sqlite3.connect(self.db_path, timeout=15)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA journal_mode=WAL;")
        return conn

    def _init_db(self) -> None:
        """Initializes relational tables and performance indexes."""
        with self._get_connection() as conn:
            conn.execute("""
            CREATE TABLE IF NOT EXISTS auctions (
                auction_id TEXT PRIMARY KEY,
                portal_id TEXT NOT NULL,
                portal_name TEXT NOT NULL,
                url TEXT NOT NULL,
                status TEXT NOT NULL,
                start_date TIMESTAMP,
                end_date TIMESTAMP,
                valuation_amount REAL DEFAULT 0.0,
                minimum_bid REAL DEFAULT 0.0,
                deposit_amount REAL DEFAULT 0.0,
                claim_amount REAL DEFAULT 0.0,
                tier TEXT DEFAULT 'TRASH',
                roi REAL DEFAULT 0.0,
                expected_net_profit REAL DEFAULT 0.0,
                expected_bid_price REAL DEFAULT 0.0,
                payload_json TEXT NOT NULL,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            );
            """)
            
            # Performance indexes
            conn.execute("CREATE INDEX IF NOT EXISTS idx_auctions_portal ON auctions (portal_id);")
            conn.execute("CREATE INDEX IF NOT EXISTS idx_auctions_tier ON auctions (tier);")
            conn.execute("CREATE INDEX IF NOT EXISTS idx_auctions_end_date ON auctions (end_date);")

            # Staging table for raw downloads (Phase 1 Staging)
            conn.execute("""
            CREATE TABLE IF NOT EXISTS staged_auctions (
                auction_id TEXT PRIMARY KEY,
                portal_id TEXT NOT NULL,
                portal_name TEXT NOT NULL,
                url TEXT NOT NULL,
                raw_description TEXT,
                pdf_text_blocks_json TEXT,
                basic_info_json TEXT,
                processed INTEGER DEFAULT 0,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            );
            """)
            conn.execute("CREATE INDEX IF NOT EXISTS idx_staged_processed ON staged_auctions (processed);")
            conn.commit()
            logger.info(f"Initialized SQLite auction database & staging tables at {self.db_path}.")

    def save_auction(self, auction: Auction) -> bool:
        """Inserts or updates an auction record into the SQLite database."""
        val = auction.valuation
        tier = val.tier.value if val else "TRASH"
        roi = val.roi if val else 0.0
        enp = val.expected_net_profit if val else 0.0
        ebp = val.expected_bid_price if val else 0.0
        
        payload = auction.model_dump_json()

        try:
            with self._get_connection() as conn:
                conn.execute("""
                INSERT INTO auctions (
                    auction_id, portal_id, portal_name, url, status,
                    start_date, end_date, valuation_amount, minimum_bid,
                    deposit_amount, claim_amount, tier, roi, expected_net_profit,
                    expected_bid_price, payload_json
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(auction_id) DO UPDATE SET
                    portal_id=excluded.portal_id,
                    portal_name=excluded.portal_name,
                    url=excluded.url,
                    status=excluded.status,
                    end_date=excluded.end_date,
                    valuation_amount=excluded.valuation_amount,
                    minimum_bid=excluded.minimum_bid,
                    tier=excluded.tier,
                    roi=excluded.roi,
                    expected_net_profit=excluded.expected_net_profit,
                    expected_bid_price=excluded.expected_bid_price,
                    payload_json=excluded.payload_json;
                """, (
                    auction.auction_id,
                    auction.portal_id,
                    auction.portal_name,
                    auction.url,
                    auction.status,
                    auction.start_date.isoformat() if auction.start_date else None,
                    auction.end_date.isoformat() if auction.end_date else None,
                    auction.valuation_amount,
                    auction.minimum_bid,
                    auction.deposit_amount,
                    auction.claim_amount,
                    tier,
                    roi,
                    enp,
                    ebp,
                    payload
                ))
                conn.commit()
                logger.info(f"Saved auction {auction.auction_id} to SQLite DB.")
                return True
        except Exception as e:
            logger.error(f"Error saving auction {auction.auction_id} to SQLite DB: {e}")
            return False

    def exists(self, auction_id: str) -> bool:
        """Instant 0-ms check to determine if an auction ID exists in the relational database."""
        try:
            with self._get_connection() as conn:
                cursor = conn.execute("SELECT 1 FROM auctions WHERE auction_id = ? LIMIT 1;", (auction_id,))
                return cursor.fetchone() is not None
        except Exception as e:
            logger.error(f"Error checking existence of {auction_id} in SQLite DB: {e}")
            return False

    def load_auction(self, auction_id: str) -> Optional[Auction]:
        """Loads an auction record by ID from the database."""
        try:
            with self._get_connection() as conn:
                cursor = conn.execute("SELECT payload_json FROM auctions WHERE auction_id = ? LIMIT 1;", (auction_id,))
                row = cursor.fetchone()
                if row and row["payload_json"]:
                    data = json.loads(row["payload_json"])
                    return Auction.model_validate(data)
        except Exception as e:
            logger.error(f"Error loading auction {auction_id} from SQLite DB: {e}")
        return None

    def query_opportunities(self, tier: str = "GOLD", limit: int = 50) -> List[Auction]:
        """Queries opportunities filtered by tier (GOLD, SILVER)."""
        results: List[Auction] = []
        try:
            with self._get_connection() as conn:
                cursor = conn.execute(
                    "SELECT payload_json FROM auctions WHERE tier = ? ORDER BY roi DESC LIMIT ?;",
                    (tier.upper(), limit)
                )
                for row in cursor.fetchall():
                    data = json.loads(row["payload_json"])
                    results.append(Auction.model_validate(data))
        except Exception as e:
            logger.error(f"Error querying opportunities from SQLite DB: {e}")
        return results

    def query_top_opportunities(self, limit: int = 5) -> List[Auction]:
        """Queries active top opportunities (GOLD and SILVER) ordered by ROI descending."""
        results: List[Auction] = []
        try:
            with self._get_connection() as conn:
                cursor = conn.execute(
                    "SELECT payload_json FROM auctions WHERE tier IN ('GOLD', 'SILVER') ORDER BY roi DESC LIMIT ?;",
                    (limit,)
                )
                for row in cursor.fetchall():
                    data = json.loads(row["payload_json"])
                    results.append(Auction.model_validate(data))
        except Exception as e:
            logger.error(f"Error querying top opportunities from SQLite DB: {e}")
        return results

    def search_auctions(self, keyword: str, limit: int = 5) -> List[Auction]:
        """Searches active auctions by keyword in json payload ordered by ROI descending."""
        results: List[Auction] = []
        try:
            safe_keyword = keyword.lower().replace("%", "\\%").replace("_", "\\_")
            with self._get_connection() as conn:
                cursor = conn.execute(
                    "SELECT payload_json FROM auctions WHERE LOWER(payload_json) LIKE ? ESCAPE '\\' AND tier != 'TRASH' ORDER BY roi DESC LIMIT ?;",
                    (f"%{safe_keyword}%", limit)
                )
                for row in cursor.fetchall():
                    data = json.loads(row["payload_json"])
                    results.append(Auction.model_validate(data))
        except Exception as e:
            logger.error(f"Error searching auctions in SQLite DB: {e}")
        return results

    def query_by_budget(self, max_budget: float, limit: int = 5) -> List[Auction]:
        """Queries opportunities where expected_bid_price <= max_budget ordered by ROI descending."""
        results: List[Auction] = []
        try:
            with self._get_connection() as conn:
                cursor = conn.execute(
                    "SELECT payload_json FROM auctions WHERE expected_bid_price <= ? AND tier != 'TRASH' ORDER BY roi DESC LIMIT ?;",
                    (max_budget, limit)
                )
                for row in cursor.fetchall():
                    data = json.loads(row["payload_json"])
                    results.append(Auction.model_validate(data))
        except Exception as e:
            logger.error(f"Error querying auctions by budget in SQLite DB: {e}")
        return results

    def get_stats(self) -> Dict[str, Any]:
        """Returns statistical counters of database entries."""
        stats: Dict[str, Any] = {
            "total": 0,
            "gold": 0,
            "silver": 0,
            "trash": 0,
            "portals": {}
        }
        try:
            with self._get_connection() as conn:
                cursor = conn.execute("SELECT COUNT(*) as cnt FROM auctions;")
                row = cursor.fetchone()
                if row:
                    stats["total"] = row["cnt"]

                cursor = conn.execute("SELECT tier, COUNT(*) as cnt FROM auctions GROUP BY tier;")
                for row in cursor.fetchall():
                    t_key = row["tier"].lower()
                    if t_key in stats:
                        stats[t_key] = row["cnt"]

                cursor = conn.execute("SELECT portal_name, COUNT(*) as cnt FROM auctions GROUP BY portal_name;")
                for row in cursor.fetchall():
                    stats["portals"][row["portal_name"]] = row["cnt"]
        except Exception as e:
            logger.error(f"Error getting DB stats: {e}")
        return stats

    def save_staged_auction(
        self,
        auction_id: str,
        portal_id: str,
        portal_name: str,
        url: str,
        raw_description: str,
        pdf_text_blocks: List[str],
        basic_info: Dict[str, Any]
    ) -> bool:
        """Saves raw scraped auction payload to SQLite staging table (Phase 1 Staging)."""
        try:
            with self._get_connection() as conn:
                conn.execute("""
                INSERT INTO staged_auctions (
                    auction_id, portal_id, portal_name, url,
                    raw_description, pdf_text_blocks_json, basic_info_json, processed
                ) VALUES (?, ?, ?, ?, ?, ?, ?, 0)
                ON CONFLICT(auction_id) DO UPDATE SET
                    portal_id=excluded.portal_id,
                    portal_name=excluded.portal_name,
                    url=excluded.url,
                    raw_description=excluded.raw_description,
                    pdf_text_blocks_json=excluded.pdf_text_blocks_json,
                    basic_info_json=excluded.basic_info_json;
                """, (
                    auction_id,
                    portal_id,
                    portal_name,
                    url,
                    raw_description,
                    json.dumps(pdf_text_blocks, default=str),
                    json.dumps(basic_info, default=str)
                ))
                conn.commit()
                return True
        except Exception as e:
            logger.error(f"Error saving staged auction {auction_id}: {e}")
            return False

    def get_unprocessed_staged_auctions(self, limit: int = 500) -> List[Dict[str, Any]]:
        """Returns all unprocessed staged auctions from Phase 1 for Phase 2 AI batch processing."""
        results: List[Dict[str, Any]] = []
        try:
            with self._get_connection() as conn:
                cursor = conn.execute(
                    "SELECT auction_id, portal_id, portal_name, url, raw_description, pdf_text_blocks_json, basic_info_json FROM staged_auctions WHERE processed = 0 ORDER BY created_at ASC LIMIT ?;",
                    (limit,)
                )
                for row in cursor.fetchall():
                    results.append({
                        "auction_id": row["auction_id"],
                        "portal_id": row["portal_id"],
                        "portal_name": row["portal_name"],
                        "url": row["url"],
                        "raw_description": row["raw_description"],
                        "pdf_text_blocks": json.loads(row["pdf_text_blocks_json"]) if row["pdf_text_blocks_json"] else [],
                        "basic_info": json.loads(row["basic_info_json"]) if row["basic_info_json"] else {}
                    })
        except Exception as e:
            logger.error(f"Error fetching unprocessed staged auctions: {e}")
        return results

    def mark_staged_processed(self, auction_id: str) -> bool:
        """Marks a staged auction as processed in SQLite staging table."""
        try:
            with self._get_connection() as conn:
                conn.execute("UPDATE staged_auctions SET processed = 1 WHERE auction_id = ?;", (auction_id,))
                conn.commit()
                return True
        except Exception as e:
            logger.error(f"Error marking staged auction {auction_id} as processed: {e}")
            return False


