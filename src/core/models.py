from datetime import datetime
from enum import Enum
from typing import Optional, List
from pydantic import BaseModel, Field

class LiquidityCategory(str, Enum):
    HIGH = "HIGH"
    MEDIUM = "MEDIUM"
    LOW = "LOW"

class HandlingCategory(str, Enum):
    MANAGEABLE = "MANAGEABLE"          # Fits in home/car trunk, no warehouse needed
    BULK_WAREHOUSE = "BULK_WAREHOUSE"  # Voluminous/heavy, requires van, warehouse or B2B liquidator

class OpportunityTier(str, Enum):
    GOLD = "GOLD"
    SILVER = "SILVER"
    TRASH = "TRASH"

class ItemDetails(BaseModel):
    category: Optional[str] = Field(None, description="Broad category (e.g., Electronics, Vehicles, Tools, Furniture)")
    brand: Optional[str] = Field(None, description="Brand of the item (e.g., Apple, HP, Bosch)")
    model: Optional[str] = Field(None, description="Specific model or version")
    specifications: Optional[str] = Field(None, description="Technical specs (RAM, CPU, motor size, dimensions)")
    year_or_age: Optional[str] = Field(None, description="Manufacturing year or estimated age")
    description: str = Field(..., description="Detailed description of the item")
    quantity: int = Field(1, description="Number of units in the lot")
    condition: str = Field("Unknown", description="Physical state (e.g., New, Used, Broken, Unknown)")
    estimated_market_value: float = Field(0.0, description="Estimated second-hand market value per unit")
    market_price_min: float = Field(0.0, description="Estimated lower-bound second-hand market price per unit")
    market_price_max: float = Field(0.0, description="Estimated upper-bound second-hand market price per unit")
    liquidity: LiquidityCategory = Field(LiquidityCategory.MEDIUM, description="How fast this item can be sold")
    handling_type: HandlingCategory = Field(HandlingCategory.MANAGEABLE, description="MANAGEABLE (fits in home/car) vs BULK_WAREHOUSE (requires warehouse/van)")

class AuctionValuation(BaseModel):
    expected_bid_price: float = Field(0.0, description="Estimated winning bid (EBP)")
    transaction_costs: float = Field(0.0, description="Taxes and admin fees (ETC)")
    logistics_costs: float = Field(0.0, description="Storage and transport fees (ELC)")
    risk_contingency_costs: float = Field(0.0, description="Estimated repair, defect, and risk contingency costs (ERC)")
    expected_net_profit: float = Field(0.0, description="Final estimated net profit (ENP)")
    roi: float = Field(0.0, description="Return on Investment percentage")
    tier: OpportunityTier = Field(OpportunityTier.TRASH, description="Profitability classification")
    is_vip_brand_match: bool = Field(False, description="True if lot contains a high-demand target brand from watchlist")
    is_local_opportunity: bool = Field(False, description="True if auction is in user's home province")

class QuantitativeMetric(BaseModel):
    name: str = Field(..., description="Metric name (e.g., hours_used, mileage_km, length_m, tonnage)")
    value: float = Field(0.0, description="Numerical value")
    unit: Optional[str] = Field(None, description="Unit of measurement (e.g., km, hours, meters, EUR, HP)")

class PdfAnalysis(BaseModel):
    document_type: str = Field("Unknown", description="Document type (e.g., Pericial Valuation Report, Judicial Edict, Tender Conditions)")
    appraiser_valuation_amount: float = Field(0.0, description="Valuation amount explicitly stated in the PDF report in Euros")
    asset_condition_score: str = Field("Unknown", description="Overall physical condition score (e.g., EXCELLENT, GOOD, FAIR, POOR, DEFECTIVE)")
    operational_status: str = Field("Unknown", description="Operational state (e.g., Operational, Requires Repairs, Non-Operational)")
    identified_defects_and_liabilities: List[str] = Field(default_factory=list, description="Specific damages, missing components, or legal encumbrances listed in the PDF")
    key_risk_factors: List[str] = Field(default_factory=list, description="Key risk factors identified for bidding and transport")
    quantitative_metrics: List[QuantitativeMetric] = Field(default_factory=list, description="Key numerical metrics extracted from the PDF text")
    executive_summary: str = Field("", description="Concise quantitative summary of the asset evaluation from the PDF text")

class Auction(BaseModel):
    auction_id: str = Field(..., description="Unique auction identifier")
    portal_id: str = Field("boe", description="Origin portal identifier (e.g., 'boe', 'escrapalia', 'eactivos', 'gobid')")
    portal_name: str = Field("BOE (Judicial)", description="Human-readable origin portal name")
    url: str = Field(..., description="Direct URL to the auction detail page")
    image_url: Optional[str] = Field(None, description="Direct URL to primary lot photo if available")
    location: Optional[str] = Field("España", description="Province or geographic location of the asset")
    source_title: Optional[str] = Field(None, description="Original auction or lot title from the source portal")
    source_details: Optional[str] = Field(None, description="Original identifying metadata from the source portal")
    status: str = Field(..., description="Current status of the auction")
    start_date: Optional[datetime] = None
    end_date: Optional[datetime] = None
    
    # Financial fields from BOE
    valuation_amount: float = Field(0.0, description="Official court appraisal (V)")
    claim_amount: float = Field(0.0, description="Debt being claimed (C)")
    minimum_bid: float = Field(0.0, description="Minimum starting bid (M)")
    deposit_amount: float = Field(0.0, description="5% guarantee deposit (D)")
    
    # PDF Document Attachment Traceability & Structured Analysis
    has_pdf_attachments: bool = Field(False, description="True if PDF edicts/perito documents were discovered and extracted")
    pdf_attachments_count: int = Field(0, description="Number of PDF attachments downloaded and parsed")
    pdf_extracted_text_length: int = Field(0, description="Total characters of plain text extracted from attached PDFs")
    pdf_extracted_text_preview: Optional[str] = Field(None, description="First 500 characters of extracted text from attached PDFs for audit verification")
    pdf_analysis: Optional[PdfAnalysis] = Field(None, description="Quantitative analysis extracted from attached PDF documents")
    
    # Processed data
    items: List[ItemDetails] = Field(default_factory=list)
    valuation: Optional[AuctionValuation] = None
    
    processed_at: datetime = Field(default_factory=datetime.now)

class RawAuction(BaseModel):
    portal_id: str = Field(..., description="Unique portal identifier (e.g., 'boe', 'escrapalia', 'eactivos', 'gobid')")
    source_auction_id: str = Field(..., description="Native auction ID from the source portal")
    url: str = Field(..., description="Direct URL to the auction listing page")
    image_url: Optional[str] = Field(None, description="Direct URL to primary lot photo if available")
    title: str = Field(..., description="Original auction or lot title")
    description: str = Field("", description="Cleaned description or details text")
    category_hint: str = Field("General", description="Category suggested by the portal")
    end_date: Optional[datetime] = Field(None, description="Auction closing deadline")
    starting_bid: float = Field(0.0, description="Starting bid or current price in Euros")
    valuation_amount: float = Field(0.0, description="Official appraisal value if available")
    deposit_amount: float = Field(0.0, description="Required bidding deposit if available")
    location: Optional[str] = Field(None, description="Province or geographic location")
    pdf_urls: List[str] = Field(default_factory=list, description="URLs to attached PDF documents")
    raw_payload: dict = Field(default_factory=dict, description="Raw metadata dict for traceability")
