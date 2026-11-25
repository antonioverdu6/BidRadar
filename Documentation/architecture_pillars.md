# Architecture Pillars: BOE Auction Tracker

## 1. Ingestion & Staging Pillar (`src/ingestion/`)
- **Staging Batch ETL Strategy**: Two-phase ingestion decoupling raw web scraping & PDF extraction (Phase 1) from offline AI semantic parsing (Phase 2). Eliminates API rate limits and prevents target portal firewall/WAF blocks.
- **Phase 1 Ingestion (`MultiPortalFetcher.fetch_and_stage_raw_auctions`)**: Scrapes 100% of raw metadata, item descriptions, and PDF perito text blocks across 9 portals, saving payloads directly to SQLite staging database (`staged_auctions`) and local JSON disk backup at 0 AI token cost.
- **Connection Optimization**: High-performance HTTP connection pooling (`get_async_client()`, `max_keepalive_connections=20`, `max_connections=30`) eliminating socket churn and TLS handshake overhead.
- **HTML Parsing Engine Standard (`selectolax.lexbor.LexborHTMLParser`)**: All web scraping connectors utilize the Lexbor engine backend (`from selectolax.lexbor import LexborHTMLParser as HTMLParser`), adhering strictly to modern HTML5 parsing specifications and deprecating legacy Modest engine parsers for optimal DOM traversal speed and CI/CD validation compliance.
- **PDF Text Extraction**: Automated download and text extraction of attached judicial edicts & perito valuation reports (`.pdf`) using `PdfParser` (`pypdf`).
- **Multi-Portal Connector Architecture (`src/ingestion/connectors/`)**: Supports BOE Judicial (`BoeClient`), Escrapalia B2B (`EscrapaliaClient`), e-Activos (`EActivosClient`), Gobid España (`GobidClient`), Seguridad Social TGSS (`TgssClient`), Troostwijk UE (`TroostwijkClient`), Activos Concursales (`ActivosConcursalesClient`), AEAT Adjudicación Directa (`AeatClient`), and PNSD Bienes Incautados (`PnsdClient`).
- **TGSS Stateful Session & High-Fidelity Table Extraction (`TgssClient`)**: The Seguridad Social portal (`w6.seg-social.es`) relies on stateful Java Servlets requiring cold session initialization (`opcion=5` $\rightarrow$ `opcion=2` $\rightarrow$ `opcion=10`). Ingestion extracts full table datasets (caption province, item model, official appraisal `valuation_amount`, starting bid `tipo_enajenacion`, cargas, lot number, and real auction closing date `end_date`), preserving structured financials during staging (`MultiPortalFetcher`).
- **Zero-Loss Data Integrity**: Does not drop auctions prior to inspection; 100% of active tangible lots are saved for offline AI analysis.

## 2. Extraction Pillar (`src/extractors/`)
- **Strategy**: 100% Local decoupled extraction architecture managed by `ExtractorFactory` (`src/extractors/factory.py`), eliminating external Cloud LLM API dependencies.
- **Local SLM Engine (`OllamaExtractor`)**: Operates against local Ollama runtime (`http://localhost:11434`, `qwen2.5:7b`) for structured JSON item extraction at 0 API cost and full data privacy.
- **Multi-Item Heuristic Regex Segmenter (`HeuristicExtractor`)**: Ultra-fast deterministic safety net operating at 0 API cost and 0 latency. Segments multi-item lot descriptions by bullets/semicolons and extracts perito PDF report metrics.
- **Local Daemon & VRAM Lifecycle (`src/utils/ollama_lifecycle.py`)**: Automatic process management for Windows/Linux. Spawns `ollama serve` in background if offline, runs Phase 2 extraction/pricing, and immediately evicts model weights (`keep_alive: 0`) from GPU VRAM upon completion, terminating the background process cleanly if spawned.
- **Hierarchical Local Fallback Chain (`FallbackChainExtractor`)**: Multi-tier local chain executing **`Ollama Local SLM` $\rightarrow$ `Heuristic Multi-Item (0-token)`**, completely removing cloud API failure modes.

## 3. Financial & Valuation Pillar (`src/valuation/`)
- **Strategy**: Deterministic legal formula evaluating financial return and net margin ($ENP = EMV - (EBP + ETC + ELC)$).
- **Geofenced Logistics Scaling**: Dynamically adjusts transport costs ($ELC$) based on proximity between asset location and user home province (`config.USER_LOCATION`, 50% transport cost discount for local lots).
- **VIP Target Brand Watchlist**: Automatically scans lot items for high-turnover target brands (`TARGET_BRANDS`: Apple, Lenovo, Dell, Bosch, Fluke, Caterpillar, etc.) and boosts promising SILVER opportunities to GOLD.
- **100% Local Secondary Market Pricing (`MarketPricer`)**: Estimates second-hand market prices using persistent local `PriceCache` (30-day TTL), local Ollama SLM inference, and deterministic category discount curves without cloud LLM API calls or blocking search requests.
- **Valuation Anomaly Guardrails (`Appraiser`)**: Automatically demotes lots with unrealistic hallucinated ROIs ($ROI > 2,000\%$ or $ENP > 100,000€$ with starting bids $< 1,000€$) or subjective artwork/prints to `TRASH`.
- **Tier Classification**: Categorizes into GOLD ($ROI \ge 50\%$ & $ENP \ge 500€$), SILVER ($ROI \ge 30\%$ & $ENP \ge 200€$), or TRASH.

## 4. Storage & Persistence Pillar (`src/storage/`)
- **SQLite Relational Engine (`DatabaseStorage`)**: Thread-safe SQLite relational database (`storage/auctions_tracker.db`) operating under Write-Ahead Logging (WAL) journal mode. Stores `auctions` index, `staged_auctions` raw queue, and performance indexes for instant queries.
- **Google Cloud Storage (GCS) Cloud Persistence (`GcsSyncManager`)**: Supports serverless execution in Google Cloud Run. Downloads `auctions_tracker.db` on cold starts, flushes transactions via `PRAGMA wal_checkpoint(TRUNCATE)`, and uploads the database back to `gs://<GCS_BUCKET_NAME>/` at 0€ server cost.
- **JSON File Backup (`Storage`)**: Partitioned backup directory tree (`storage/auctions/YYYY/MM/ID.json`) ensuring persistent human-readable inspection.

## 5. Alert & Notification Pillar (`src/alerts/`)
- **Individual Per-Product Alert Dispatcher (`AlertEngine`)**: Sends separate, elegantly structured HTML notifications to Telegram for each individual product/item (`ItemDetails`) contained within `GOLD` and `SILVER` auction lots, displaying product condition, units, logistics category, and unit/total secondary market resale pricing.
- **Smart Category & Asset Filtering (`AlertFilter`)**: Focuses exclusively on high-turnover movable goods and motor vehicles (cars, vans, industrial fleet), while strictly filtering out real estate, art prints/canvas/pop-art/decorative figurines, corporate shares or company equity ("participaciones en empresas", "participaciones sociales", "acciones"), and valuation anomalies.
- **Active Summary Quarantine (`AlertEngine.send_daily_summary`)**: Filters candidate database opportunities through `AlertFilter` and active closing dates (`end_date > now`), preventing contaminated historical auctions from entering daily summary digests.
- **Executive 1-Click Bidding Page (`TelegraphPublisher`)**: Generates instant zero-latency Telegraph Instant View summary pages containing target max bid limits, net profit ROI calculations, secondary market channel recommendations, direct auction URLs, and PDF court edict risk audits.
- **TGSS Stateless Portal Link Routing (`AlertEngine`, `TelegraphPublisher`, `TelegramBotListener`, `TgssClient`)**: Because `w6.seg-social.es` binds `opcion=13&EMB_ID=...` lot links to an ephemeral server-side Java Servlet `JSESSIONID` search list (and `opcion=5` opens a static info page without initializing search state), `resolve_portal_url` (`src/utils/http_client.py`) routes all user-facing TGSS links to the stateless Advanced Search (`opcion=6&avanzada=1`) and Guided Search (`opcion=2`) entry points while retaining the scraped `detail_url` in `raw_payload`. Similarly, Trademat links are normalized to valid Angular SPA routes (`/producto/:id` and `/pack/:id`).

## 6. Cloud Automation Pillar (Dual CI/CD Pipeline Architecture)
- **PR & Feature CI Pipeline ([`.github/workflows/ci_pr_validation.yml`](file:///C:/Users/antov/Developer/AuctionsScrapping/.github/workflows/ci_pr_validation.yml))**:
  - Triggers on `pull_request` to `pro` or `push` to non-pro development branches (`test`, `feature/*`).
  - **Parallel Job Validation Architecture**: Executes 3 independent jobs in parallel (`1. Dependencias e Imports`, `2. Test Suite`, `3. Build Check`).
- **Production CD Pipeline ([`.github/workflows/daily_tracker.yml`](file:///C:/Users/antov/Developer/AuctionsScrapping/.github/workflows/daily_tracker.yml))**:
  - Triggers on `schedule` cron (07:30 AM CET daily) or manual dispatch (`workflow_dispatch`).
  - **Persistent Storage Cache Execution**: Restores and saves the SQLite auction database (`storage/auctions_tracker.db`) via `actions/cache@v4`.
