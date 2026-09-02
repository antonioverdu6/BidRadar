# Architecture Pillars: BOE Auction Tracker

## 1. Ingestion Pillar
- **Strategy**: Asynchronous HTTP fetching using `httpx` with a shared singleton connection session pool (`get_async_client()`).
- **Connection Optimization**: High-performance HTTP connection pooling (`max_keepalive_connections=20`, `max_connections=30`) eliminating socket churn and TLS handshake overhead across all portal connectors.
- **Resilience**: Pattern-based HTML parsing with `selectolax` (Lexbor engine).
- **PDF Extraction**: Automated download and text extraction of attached judicial edicts & perito valuation reports (`.pdf`) using `PdfParser` (`pypdf`).
- **Multi-Portal Ingestion Architecture (9 Portals)**: Supports BOE Judicial (`BoeClient`), Escrapalia B2B (`EscrapaliaClient`), e-Activos (`EActivosClient`), Gobid España (`GobidClient`), Seguridad Social TGSS (`TgssClient`), Troostwijk UE (`TroostwijkClient`), Activos Concursales (`ActivosConcursalesClient`), AEAT Adjudicación Directa (`AeatClient`), and PNSD Bienes Incautados (`PnsdClient`).
- **Tangible Movable Lot Filtering**: Automatic filtering excluding real estate (`estate == True`, housing, land, flats, garages) to focus exclusively on machinery, office furniture, electronics, IT equipment, and commercial inventory.
- **Idempotency**: Local file-based check (`Storage.exists`) prevents re-processing and API waste.
- **Fail-safe**: Explicit handling of `HTTPError` and fallback values for missing metadata.

## 2. Extraction Pillar (Gemini Structured Outputs)
- **Strategy**: Semantic parsing via `gemini-2.5-flash` using the official `google-genai` SDK.
- **Optimization**: Modular design implementing `BaseExtractor` interface for clean decoupling.
- **Guaranteed Structure**: Native `response_schema` enforcement using Pydantic v2 schemas (`ItemDetailsList`), eliminating JSON parsing regex and formatting errors.
- **Reliability**: Sub-second response times and 1M token context window capable of ingesting full edicts and perito PDF attachments without truncation.

## 3. Financial & Valuation Pillar (`Appraiser`)
- **Strategy**: Deterministic legal formula evaluating financial return and net margin ($ENP = EMV - (EBP + ETC + ELC)$).
- **Geofenced Logistics Scaling**: Dynamically adjusts transport costs ($ELC$) based on proximity between asset location and user home province (`config.USER_LOCATION`, 50% transport cost discount for local lots).
- **VIP Target Brand Watchlist**: Automatically scans lot items for high-turnover target brands (`TARGET_BRANDS`: Apple, Lenovo, Dell, Bosch, Fluke, Caterpillar, etc.) and boosts promising SILVER opportunities to GOLD.
- **Secondary Market Pricing (`MarketPricer`)**: Cross-references lot items with active secondary market listings (Wallapop, eBay, Milanuncios, BackMarket, troc, AutoScout24) and estimates 7-day fast liquidation prices vs B2B wholesale prices.
- **Max Bid Limit ($EBP$)**: Calculates safe bid limit (50% official valuation or minimum bid threshold).
- **Tier Classification**: Categorizes into GOLD ($ROI \ge 50\%$ & $ENP \ge 500€$), SILVER ($ROI \ge 30\%$ & $ENP \ge 200€$), or TRASH.

## 4. Alert & Instant View Pillar (`TelegraphPublisher`)
- **Executive 1-Click Bidding Page**: Generates instant zero-latency Telegraph Instant View summary pages containing target max bid limits, net profit ROI calculations, secondary market channel recommendations, direct auction URLs, and PDF court edict risk audits.
- **Multi-Channel Distribution**: Sends real-time Telegram push notifications for GOLD/SILVER opportunities with 1-Click Instant View previews.rformance degradation and facilitates batch processing for future Phase 3 model training.

## 5. Alerting Pillar (Telegram Bot API)
- **Strategy**: Real-time asynchronous alerting engine (`AlertEngine`) using `httpx`.
- **Targeting**: Instant HTML notifications for `GOLD` and `SILVER` opportunity tiers.
- **Content**: Includes direct BOE links, financial ROI metrics, lot item descriptions, and perito PDF defect summaries.
- **Security**: Token and chat ID isolated in local `.env` environment configuration.

## 6. Cloud Automation Pillar (Dual CI/CD Pipeline Architecture)
- **PR & Feature CI Pipeline ([`.github/workflows/ci_pr_validation.yml`](file:///C:/Users/antov/Developer/AuctionsScrapping/.github/workflows/ci_pr_validation.yml))**:
  - Triggers on `pull_request` to `pro` or `push` to non-pro development branches (`test`, `feature/*`).
  - **Parallel Job Validation Architecture**: Executes 3 independent jobs in parallel (`1. Dependencias e Imports`, `2. Test Suite`, `3. Build Check`) to provide instant, simultaneous status checks on pull requests.
- **Production CD Pipeline ([`.github/workflows/daily_tracker.yml`](file:///C:/Users/antov/Developer/AuctionsScrapping/.github/workflows/daily_tracker.yml))**:
  - Triggers on `schedule` cron (07:30 AM CET daily) or manual dispatch (`workflow_dispatch`).
  - **Persistent Storage Cache Execution**: Restores and saves the SQLite auction database (`storage/auctions_tracker.db`) via `actions/cache@v4`. Eliminates git repository history bloat while preserving 0-ms idempotency checks across daily runs.

