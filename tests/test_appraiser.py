import pytest
from src.core.models import Auction, ItemDetails, LiquidityCategory, OpportunityTier
from src.valuation.appraiser import Appraiser

def test_appraiser_gold_tier():
    # Auction valued at 1,000 EUR
    # Expected Bid Price = 500 EUR (50% of valuation)
    # Transaction Costs = 50 EUR (10%)
    # Logistics Costs = 20 EUR (HIGH liquidity item)
    # Total Investment = 570 EUR
    # Estimated Market Value = 2,000 EUR
    # Expected Net Profit = 2000 - 570 = 1,430 EUR
    # ROI = 1430 / 570 * 100 = 250.8% (GOLD Tier because profit >= 500 and ROI >= 50%)
    
    auction = Auction(
        auction_id="TEST-GOLD",
        url="http://example.com",
        status="Active",
        valuation_amount=1000.0,
        claim_amount=500.0,
        minimum_bid=0.0,
        deposit_amount=50.0,
        items=[
            ItemDetails(
                category="Electronics",
                brand="Apple",
                model="iPhone 15",
                description="iPhone 15 128GB like new",
                quantity=2,
                condition="Like New",
                estimated_market_value=1000.0, # Total EMV = 2000
                liquidity=LiquidityCategory.HIGH # Logistics = 20
            )
        ]
    )
    
    valuation = Appraiser.appraise(auction)
    assert valuation.expected_bid_price == 500.0
    assert valuation.transaction_costs == 50.0
    assert valuation.logistics_costs == 20.0
    assert valuation.expected_net_profit == 1430.0 # 2000 - (500 + 50 + 20)
    assert valuation.tier == OpportunityTier.GOLD

def test_appraiser_trash_tier():
    # Auction valued at 10,000 EUR
    # Expected Bid Price = 5,000 EUR
    # Total Investment > 5,500 EUR
    # Market value is only 3,000 EUR (Bad deal)
    # Expected Net Profit = negative (TRASH Tier)
    
    auction = Auction(
        auction_id="TEST-TRASH",
        url="http://example.com",
        status="Active",
        valuation_amount=10000.0,
        claim_amount=5000.0,
        minimum_bid=0.0,
        deposit_amount=500.0,
        items=[
            ItemDetails(
                brand="Generic",
                model="Office Desks",
                description="10 wooden office desks",
                quantity=10,
                condition="Worn",
                estimated_market_value=50.0, # Total EMV = 500
                liquidity=LiquidityCategory.LOW # Logistics = 350
            )
        ]
    )
    
    valuation = Appraiser.appraise(auction)
    assert valuation.expected_net_profit < 0
    assert valuation.tier == OpportunityTier.TRASH

def test_appraiser_demotes_art_and_prints_to_trash():
    auction = Auction(
        auction_id="TEST-ART-PRINT",
        url="https://www.escrapalia.com/es/lote/street-angel",
        status="Active",
        valuation_amount=300.0,
        minimum_bid=150.0,
        items=[
            ItemDetails(
                category="Commercial Stock",
                description="L.A.W French Nueva serie, impresiones limitadas",
                specifications="Impresión en vinilo sobre aluminio",
                quantity=30,
                estimated_market_value=1000.0,
                liquidity=LiquidityCategory.HIGH
            )
        ]
    )
    val = Appraiser.appraise(auction)
    assert val.tier == OpportunityTier.TRASH

def test_appraiser_demotes_hallucinated_anomaly_roi_to_trash():
    auction = Auction(
        auction_id="TEST-ANOMALY-ROI",
        url="http://example.com/lot",
        status="Active",
        valuation_amount=200.0,
        minimum_bid=100.0,
        items=[
            ItemDetails(
                category="Tools",
                description="Generic set of screwdrivers",
                quantity=1,
                estimated_market_value=500000.0,  # Insane hallucination on 100€ bid
                liquidity=LiquidityCategory.MEDIUM
            )
        ]
    )
    val = Appraiser.appraise(auction)
    assert val.tier == OpportunityTier.TRASH
