# Architecture Pillars: BOE Auction Tracker

## 1. Ingestion Pillar
- **Strategy**: Asynchronous HTTP fetching using `httpx` for high performance.
- **Resilience**: Pattern-based HTML parsing with `selectolax` (Lexbor engine).
- **PDF Extraction**: Automated download and text extraction of attached judicial edicts & perito valuation reports (`.pdf`) using `PdfParser` (`pypdf`).
- **Multi-Portal Ingestion Architecture**: Supports public judicial BOE auctions (`BoeClient`), commercial B2B liquidations (`EscrapaliaClient`), bankruptcy portals (`EActivosClient`, `GobidClient`), Seguridad Social seized asset auctions (`TgssClient`), and European industrial liquidation portals (`TroostwijkClient`).
- **Tangible Movable Lot Filtering**: Automatic filtering (`EscrapaliaParser.is_tangible_movable_lot`) excluding real estate (`estate == True`), vehicles, credits, and company shares to focus exclusively on machinery, office furniture, electronics, and commercial inventory.
- **Idempotency**: Local file-based check (`Storage.exists`) prevents re-processing and API waste.
- **Fail-safe**: Explicit handling of `HTTPError` and fallback values for missing metadata.

## 2. Extraction Pillar (Gemini Structured Outputs)
- **Strategy**: Semantic parsing via `gemini-2.5-flash` using the official `google-genai` SDK.
- **Optimization**: Modular design implementing `BaseExtractor` interface for clean decoupling.
- **Guaranteed Structure**: Native `response_schema` enforcement using Pydantic v2 schemas (`ItemDetailsList`), eliminating JSON parsing regex and formatting errors.
- **Reliability**: Sub-second response times and 1M token context window capable of ingesting full edicts and perito PDF attachments without truncation.

## 3. Valuation Pillar
- **Strategy**: Deterministic financial formulas based on Spanish judicial auction law (50% valuation target).
- **Heuristics**: Logistics costs are weighted by liquidity categories (e.g., small electronics vs. heavy furniture).
- **Classification**: Three-tier system (GOLD, SILVER, TRASH) allows for focused alerting.

## 4. Storage Pillar
- **Strategy**: Minimalist, human-readable JSON files structured by date.
- **Scalability**: Sub-directory partitioning (`YYYY/MM/`) prevents directory performance degradation and facilitates batch processing for future Phase 3 model training.

## 5. Alerting Pillar (Telegram Bot API)
- **Strategy**: Real-time asynchronous alerting engine (`AlertEngine`) using `httpx`.
- **Targeting**: Instant HTML notifications for `GOLD` and `SILVER` opportunity tiers.
- **Content**: Includes direct BOE links, financial ROI metrics, lot item descriptions, and perito PDF defect summaries.
- **Security**: Token and chat ID isolated in local `.env` environment configuration.

## 6. Cloud Automation Pillar (Dual CI/CD Pipeline Architecture)
- **PR & Feature CI Pipeline ([`.github/workflows/ci_pr_validation.yml`](file:///C:/Users/antov/Developer/AuctionsScrapping/.github/workflows/ci_pr_validation.yml))**:
  - Triggers on `pull_request` to `pro` or `push` to non-pro development branches (`test`, `feature/*`).
  - **Stage 1 (Check Dependencies & Imports)**: Validates requirement resolution and AST module import integrity (`pkgutil.walk_packages`).
  - **Stage 2 (Unit & Integration Tests)**: Executes full Pytest suite (41/41 tests).
  - **Stage 3 (Build & Dry-Run Validation)**: Validates entrypoint compilation (`main.py`) before permitting merge into production.
- **Production CD Pipeline ([`.github/workflows/daily_tracker.yml`](file:///C:/Users/antov/Developer/AuctionsScrapping/.github/workflows/daily_tracker.yml))**:
  - Triggers on `schedule` cron (07:30 AM CET daily), manual dispatch, or `push` to `pro`.
  - **Stage 1 (Pre-flight Checks)**: Runs pre-execution dependency & test validation.
  - **Stage 2 (Production Execution)**: Executes [`main.py`](file:///C:/Users/antov/Developer/AuctionsScrapping/main.py#L1) pipeline with encrypted secrets.
  - **Stage 3 (Persistence Sync)**: Auto-commits updated auction database storage (`storage/*`) back to repository.

