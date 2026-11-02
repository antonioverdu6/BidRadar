import pytest
import tempfile
from pathlib import Path
from datetime import datetime
from src.storage.database import DatabaseStorage
from src.core.models import Auction, ItemDetails, AuctionValuation, OpportunityTier

def test_database_storage_crud():
    with tempfile.NamedTemporaryFile(suffix=".db", delete=False) as tmp:
        db_path = Path(tmp.name)

    db = DatabaseStorage(db_path=db_path)
    
    # 1. Test non-existence
    assert db.exists("TEST-001") is False

    # 2. Insert test auction
    auction = Auction(
        auction_id="TEST-001",
        portal_id="escrapalia",
        portal_name="Escrapalia",
        url="https://www.escrapalia.com/es/lote/test-001",
        status="Active",
        valuation_amount=1000.0,
        minimum_bid=200.0,
        valuation=AuctionValuation(
            expected_bid_price=500.0,
            transaction_costs=50.0,
            logistics_costs=20.0,
            expected_net_profit=430.0,
            roi=75.4,
            tier=OpportunityTier.GOLD
        )
    )

    success = db.save_auction(auction)
    assert success is True

    # 3. Test existence (0-ms query)
    assert db.exists("TEST-001") is True

    # 4. Test loading
    loaded = db.load_auction("TEST-001")
    assert loaded is not None
    assert loaded.auction_id == "TEST-001"
    assert loaded.portal_name == "Escrapalia"
    assert loaded.valuation.tier == OpportunityTier.GOLD

    # 5. Query opportunities
    gold_list = db.query_opportunities("GOLD")
    assert len(gold_list) == 1
    assert gold_list[0].auction_id == "TEST-001"

    try:
        if db_path.exists():
            db_path.unlink(missing_ok=True)
    except PermissionError:
        pass


def test_gcs_sync_manager_local_fallback():
    from src.storage.gcs_sync import GcsSyncManager
    
    # When no bucket is set, it defaults to safe local no-op
    mgr = GcsSyncManager(bucket_name=None)
    assert mgr.is_enabled is False
    assert mgr.download_db() is True
    assert mgr.upload_db() is True
