# Architecture Pillars: BOE Auction Tracker

## 1. Ingestion & Staging Pillar (`src/ingestion/`)
- **Staging Batch ETL Strategy**: Two-phase ingestion decoupling raw web scraping & PDF extraction (Phase 1) from offline AI semantic parsing (Phase 2). Eliminates API rate limits and prevents target portal firewall/WAF blocks.
- **Phase 1 Ingestion (`MultiPortalFetcher.fetch_and_stage_raw_auctions`)**: Scrapes 100% of raw metadata, item descriptions, and PDF perito text blocks across 9 portals, saving payloads directly to SQLite staging database (`staged_auctions`) and local JSON disk backup at 0 AI token cost.
- **Connection Optimization**: High-performance HTTP connection pooling (`get_async_client()`, `max_keepalive_connections=20`, `max_connections=30`) eliminating socket churn and TLS handshake overhead.
- **PDF Text Extraction**: Automated download and text extraction of attached judicial edicts & perito valuation reports (`.pdf`) using `PdfParser` (`pypdf`).
- **Multi-Portal Connector Architecture (`src/ingestion/connectors/`)**: Supports BOE Judicial (`BoeClient`), Escrapalia B2B (`EscrapaliaClient`), e-Activos (`EActivosClient`), Gobid España (`GobidClient`), Seguridad Social TGSS (`TgssClient`), Troostwijk UE (`TroostwijkClient`), Activos Concursales (`ActivosConcursalesClient`), AEAT Adjudicación Directa (`AeatClient`), and PNSD Bienes Incautados (`PnsdClient`).
- **Zero-Loss Data Integrity**: Does not drop auctions prior to inspection; 100% of active tangible lots are saved for offline AI analysis.

## 2. Extraction Pillar (`src/extractors/`)
- **Strategy**: Decoupled multi-provider extraction architecture managed by `ExtractorFactory` (`src/extractors/factory.py`).
- **Primary Cloud 0€ Engine (`GroqExtractor`)**: High-performance cloud LLM engine powered by active `qwen/qwen3.6-27b` via Groq Cloud API (~500 tokens/sec, 14.4k requests/day free at 0.00€ cost). Performs multi-item lot extraction and quantitative perito PDF report analysis.
- **Dedicated Cloud SLM Server (`OllamaExtractor`)**: Connects to dedicated Modal Labs cloud endpoint (`scratch/modal_ollama.py`) running `Qwen 2.5 7B` on Nvidia T4 GPU with scale-to-zero (0.00€ idle cost).
- **Gemini Cloud Fallback (`GeminiExtractor`)**: Maintained as cloud fallback using `gemini-2.0-flash`.
- **Multi-Item Heuristic Regex Segmenter (`HeuristicExtractor`)**: Deterministic safety net operating at 0 API token cost and 0 latency. Segments multi-item lot descriptions by bullets/semicolons into distinct `ItemDetails` objects.
- **Hierarchical Fallback Chain (`FallbackChainExtractor`)**: Multi-tier chain trying **`Groq Cloud` $\rightarrow$ `Modal Dedicated SLM` $\rightarrow$ `Gemini Cloud` $\rightarrow$ `Heuristic Multi-Item`**.

## 3. Financial & Valuation Pillar (`src/valuation/`)
- **Strategy**: Deterministic legal formula evaluating financial return and net margin ($ENP = EMV - (EBP + ETC + ELC)$).
- **Geofenced Logistics Scaling**: Dynamically adjusts transport costs ($ELC$) based on proximity between asset location and user home province (`config.USER_LOCATION`, 50% transport cost discount for local lots).
- **VIP Target Brand Watchlist**: Automatically scans lot items for high-turnover target brands (`TARGET_BRANDS`: Apple, Lenovo, Dell, Bosch, Fluke, Caterpillar, etc.) and boosts promising SILVER opportunities to GOLD.
- **Secondary Market Pricing (`MarketPricer`)**: Cross-references lot items with active secondary market listings (Wallapop, eBay, Milanuncios, BackMarket, troc, AutoScout24) and estimates 7-day fast liquidation prices vs B2B wholesale prices.
- **Tier Classification**: Categorizes into GOLD ($ROI \ge 50\%$ & $ENP \ge 500€$), SILVER ($ROI \ge 30\%$ & $ENP \ge 200€$), or TRASH.

## 4. Storage & Persistence Pillar (`src/storage/`)
- **SQLite Relational Engine (`DatabaseStorage`)**: Thread-safe SQLite relational database (`storage/auctions_tracker.db`) operating under Write-Ahead Logging (WAL) journal mode. Stores `auctions` index, `staged_auctions` raw queue, and performance indexes for instant queries.
- **JSON File Backup (`Storage`)**: Partitioned backup directory tree (`storage/auctions/YYYY/MM/ID.json`) ensuring persistent human-readable inspection.

## 5. Alert & Notification Pillar (`src/alerts/`)
- **Real-Time Push Engine (`AlertEngine`)**: Sends HTML notifications to Telegram for `GOLD` and `SILVER` opportunity tiers.
- **Executive 1-Click Bidding Page (`TelegraphPublisher`)**: Generates instant zero-latency Telegraph Instant View summary pages containing target max bid limits, net profit ROI calculations, secondary market channel recommendations, direct auction URLs, and PDF court edict risk audits.

## 6. Cloud Automation Pillar (Dual CI/CD Pipeline Architecture)
- **PR & Feature CI Pipeline ([`.github/workflows/ci_pr_validation.yml`](file:///C:/Users/antov/Developer/AuctionsScrapping/.github/workflows/ci_pr_validation.yml))**:
  - Triggers on `pull_request` to `pro` or `push` to non-pro development branches (`test`, `feature/*`).
  - **Parallel Job Validation Architecture**: Executes 3 independent jobs in parallel (`1. Dependencias e Imports`, `2. Test Suite`, `3. Build Check`).
- **Production CD Pipeline ([`.github/workflows/daily_tracker.yml`](file:///C:/Users/antov/Developer/AuctionsScrapping/.github/workflows/daily_tracker.yml))**:
  - Triggers on `schedule` cron (07:30 AM CET daily) or manual dispatch (`workflow_dispatch`).
  - **Persistent Storage Cache Execution**: Restores and saves the SQLite auction database (`storage/auctions_tracker.db`) via `actions/cache@v4`.
