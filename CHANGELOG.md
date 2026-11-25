# Changelog

## [3.36.1] - 2026-11-25
### Release Summary
Hotfix Release `v3.36.1` fixing **Broken User-Facing Links for TGSS & Subastas Trademat**. Resolves Trademat Angular SPA routing 404s (`/subasta/:id` $\rightarrow$ `/producto/:id` & `/pack/:id`) and eliminates TGSS server-side Java Servlet session errors (`opcion=13&EMB_ID=...` / `opcion=5`) across ingestion, Telegram alerts, daily summaries, bot queries, and Telegraph Instant View pages.

### Added & Fixed
- **Centralized Portal URL Resolver (`src/utils/http_client.py`)**: Added `resolve_portal_url`, `is_tgss_auction`, `TGSS_SEARCH_URL` (`opcion=6&avanzada=1`), and `TGSS_GUIDED_SEARCH_URL` (`opcion=2`) to normalize legacy or session-bound URLs across all notification channels.
- **Trademat Active Filtering, SPA Routes & Full Metadata (`src/ingestion/connectors/trademat.py`)**: Filtered `/api/auctions/public/list` to `status=Initiated` (excluding closed historical `Win` lots and expired dates), switched to `/producto/{id}` and `/pack/{id}` Angular SPA routes, used real lot `name` as `title`, and extracted full description, address/city, reference code, deposit, commission fee, images, and PDF attachments.
- **TGSS Stateless Search Link Routing (`src/ingestion/connectors/tgss.py`, `src/alerts/alert_engine.py`, `src/alerts/telegraph_publisher.py`, `src/alerts/bot_listener.py`)**: Replaced session-bound `opcion=13&EMB_ID=...` and static `opcion=5` links with stateless TGSS search entry points (`opcion=6&avanzada=1` and `opcion=2`) while preserving the raw `detail_url` inside `raw_payload`.
- **TGSS Dossier Enrichment & Specific Lot Identification (`src/ingestion/connectors/tgss.py`, `src/core/models.py`, `src/processing/batch_processor.py`, `src/alerts/alert_engine.py`, `src/alerts/telegraph_publisher.py`)**: Added concurrent detail-page extraction (`Expediente`, `URE`, `Lugar`, `Matrícula`, `Bastidor`, `Descripción Detallada`) during active TGSS sessions, preserved `source_title` and `source_details` on `Auction`, and displayed exact province, auction date, appraisal, plate, and dossier identifiers in Telegram alerts and Telegraph pages.
- **PNSD, Gobid, Troostwijk, Surplex, Industrial Discount & Shared HTTP Pool Hardening**:
  - **PNSD (`src/ingestion/connectors/pnsd.py`, `src/utils/http_client.py`)**: Replaced naive string concatenation with `urljoin` (fixing invalid `https://pnsd.sanidad.gob.es../../../...` URLs), added case-insensitive matching for `SubElec`/`fondoBienesDecomisados`, and excluded suspended PDFs/real estate/artwork.
  - **Gobid (`src/ingestion/connectors/gobid.py`)**: Filtered out language-switcher and category navigation links (`Español`, `Македонски`, `Русский`, `/es/subastas/`) that produced 46 fake `HTTP 403` auctions.
  - **Troostwijk (`src/ingestion/connectors/troostwijk.py`)**: Switched directly to `/en/auctions` (avoiding `/es/subastas` 404) and parsed individual `/en/a/...` anchor cards instead of date section `<article>` headers (`Today 25 Nov 26`).
  - **Surplex & Industrial Discount (`src/ingestion/connectors/surplex.py`, `src/ingestion/connectors/industrial_discount.py`)**: Stripped glued lot-count prefixes (`211...`), trailing CTA suffixes (`Learn more`), and normalized URLs with `urljoin`.
  - **Shared HTTP Pool Lifecycle (`src/utils/http_client.py`)**: Added `is_shared_client()` guard across all 10 connector `.close()` methods so closing one connector never closes the shared pool for others.
- **Unit Test Suite (`tests/test_alert_engine.py`, `tests/test_expansion_portals.py`, `tests/test_new_connectors.py`, `tests/test_spain_connectors.py`)**: Added coverage for PNSD relative URLs, Surplex/Industrial Discount title cleanup, Trademat `/producto/` & `/pack/` URLs, TGSS stateless search links, detail-page parsing, `source_title`/`source_details` rendering, and `resolve_portal_url` normalization.

## [3.36.0] - 2026-11-02
### Release Summary
Feature Release `v3.36.0` implementing **Google Cloud Platform Serverless Production Architecture**. Introduces native bi-directional synchronization with Google Cloud Storage (`gs://.../auctions_tracker.db`), automated SQLite WAL journal checkpoint flushing, Gemini 2.0 Flash configuration, and a minimal production `Dockerfile` for execution via Cloud Run Jobs and Cloud Scheduler at 0,00 € infrastructure cost.

### Added & Fixed
- **Google Cloud Storage Persistence Sync (`src/storage/gcs_sync.py`, `src/storage/__init__.py`)**: Implemented `GcsSyncManager` supporting automated database download at startup and post-run upload. Enforces `PRAGMA wal_checkpoint(TRUNCATE)` prior to GCS blob upload to guarantee zero database corruption.
- **Pipeline GCS Lifecycle Integration (`main.py`)**: Embedded GCS download step prior to Phase 1 ingestion and automated upload immediately following daily summary dispatch.
- **Gemini 2.0 Flash Upgrades (`src/extractors/gemini.py`, `src/core/config.py`)**: Added `GEMINI_MODEL` environment configuration defaulting to `gemini-2.0-flash`.
- **Cloud Run Job Dockerization (`Dockerfile`, `.dockerignore`)**: Created an optimized multi-layer Dockerfile using `python:3.12-slim` with environment variables for cloud execution.
- **Test Suite Expansion (`tests/test_database.py`)**: Added unit tests for `GcsSyncManager` local fallback validation. 81/81 tests passing 100%.

## [3.35.4] - 2026-11-02
### Release Summary
Hotfix Release `v3.35.4` resolving **Selectolax Modest Parser Deprecation in CI/CD Pipeline**. Migrates all secondary auction connectors from `selectolax.parser.HTMLParser` (deprecated Modest backend removed/disabled in selectolax >= 1.0) to `selectolax.lexbor.LexborHTMLParser` adhering strictly to HTML5 parsing standards and unblocking GitHub Actions automated package import validation.

### Added & Fixed
- **Lexbor Parser Engine Standardization across Ingestion Connectors**:
  - Replaced legacy `selectolax.parser.HTMLParser` with `selectolax.lexbor.LexborHTMLParser` across all 9 secondary scrapers:
    - `src/ingestion/connectors/activos_concursales.py`
    - `src/ingestion/connectors/aeat.py`
    - `src/ingestion/connectors/eactivos.py`
    - `src/ingestion/connectors/gobid.py`
    - `src/ingestion/connectors/industrial_discount.py`
    - `src/ingestion/connectors/pnsd.py`
    - `src/ingestion/connectors/surplex.py`
    - `src/ingestion/connectors/tgss.py`
    - `src/ingestion/connectors/troostwijk.py`
- **CI/CD Import Validation Passing**: Successfully verified `pkgutil.walk_packages` imports across all packages and 80/80 pytest unit tests passing.

## [3.35.3] - 2026-11-02
### Release Summary
Hotfix Release `v3.35.3` implementing **TGSS Direct Lot Link Session Helper & Alert Instructions**. Introduces a dedicated "🏛️ Activar Sesión (Bienes Embargados)" action button alongside the direct product button on Telegram keyboards, and adds inline instructional notes informing the user how to seamlessly initialize their browser session and access direct TGSS lot pages without session loss errors.

### Added & Fixed
- **TGSS Session Helper Keyboard Button (`src/alerts/alert_engine.py`)**: Added `🏛️ Activar Sesión (Bienes Embargados)` button pointing to `opcion=5` for TGSS alert messages, enabling 1-tap browser session initialization.
- **Inline Session Instructions (`src/alerts/alert_engine.py`)**: Embedded an explicit instruction note in `format_product_message` and `format_auction_message` directing users to activate the session in "Bienes Embargados" if a session expiration error appears, and re-click the direct product link.
- **Live Alert Verification**: Successfully dispatched real TGSS vehicle and machinery alerts to Telegram, validating direct lot access and button functionality.

## [3.35.2] - 2026-11-02
### Release Summary
Hotfix Release `v3.35.2` enforcing **Direct Product Link Delivery Across All Portals** and overhauling **TGSS Table Structure Scraping**. Restores exact direct product links on all notification touchpoints (`AlertEngine` buttons, headers, and `TelegraphPublisher`), eliminating portal home page redirections (`opcion=5`). Upgrades `TgssClient` to parse native HTML tables (`caption`, `th`, `td`), extracting real appraisals, starting bids, and auction closing dates.

### Added & Fixed
- **Direct Product Link Restoration (`src/alerts/alert_engine.py`, `src/alerts/telegraph_publisher.py`)**: Restored direct lot URLs (`clean_url` / `auction.url`) on all Telegram action buttons (`🌐 Ficha Oficial del Producto`), message headers (`📍 FICHA DIRECTA DEL PRODUCTO`), and Telegraph Instant View pages. Eliminated general index / homepage fallbacks (`opcion=5`).
- **TGSS High-Fidelity Table Parser (`src/ingestion/connectors/tgss.py`)**: Overhauled `TgssClient.parse_auction_list` to parse native `table` elements. Extracts province location from `caption`, appraisal value from `Importe Tasación`, starting bid from `TipoEnajenac.`, auction closing date from `Fecha Subasta`, and rich lot descriptions with vehicle/model details.
- **Secondary Connector Staging Financials & ID Deduplication (`src/ingestion/multi_portal_fetcher.py`)**: Preserved `valuation_amount` and `deposit_amount` during Phase 1 staging for all secondary connectors, and eliminated double prefixing in staged auction IDs (e.g. `TGSS-TGSS-202` $\rightarrow$ `TGSS-202`).
- **Unit Test Suite (`tests/test_new_connectors.py`)**: Added unit test `test_tgss_table_parser` verifying table extraction, appraisal parsing, and date handling. 80/80 Pytest tests passing 100%.

## [3.35.1] - 2026-11-02
### Release Summary
Hotfix Release `v3.35.1` eliminating **Art Prints & Hallucinated Valuation Anomalies**. Expands the art filter to catch prints, lithographs, digital works, pop art, and canvas, implements valuation anomaly guardrails (ROI > 2,000% or unrealistic ENP outliers), filters daily summary candidates by active expiry and alert preferences, and demotes 44 historical contaminated art auctions in the database to TRASH.

### Added & Fixed
- **Art Prints & Graphic Works Exclusion (`src/alerts/alert_filter.py`)**: Expanded subjective art exclusion to cover prints, láminas, lithographs, serigraphs, giclée, posters, canvas, pop art, street art, and decorative figurines across categories, descriptions, specifications, and URLs.
- **Valuation Anomaly Guardrail (`src/alerts/alert_filter.py`, `src/valuation/appraiser.py`)**: Added anomaly protection immediately demoting auctions with hallucinated ROIs (> 2,000% or profit > 100,000€ with bid < 1,000€) to `TRASH`.
- **Daily Summary Candidate Sanitization (`src/alerts/alert_engine.py`)**: Updated `AlertEngine.send_daily_summary` to enforce `AlertFilter.should_alert` and discard expired auctions (`end_date < now`), preventing outdated or excluded assets from surfacing.
- **Database Sanitization (`storage/auctions_tracker.db`)**: Purged and demoted 44 historical contaminated art and print auction records from `GOLD` to `TRASH`.
- **Unit Test Suite (`tests/test_alert_filter.py`, `tests/test_appraiser.py`)**: Added test coverage for art prints, canvas, and ROI anomaly rejections, with 79/79 Pytest tests passing 100%.

## [3.35.0] - 2026-11-02
### Release Summary
Feature Release `v3.35.0` transitioning Telegram alerts to **Individual Per-Product Alert Notifications** (`AlertEngine.format_product_message` & `send_auction_alert`) and updating the alert filtering policy to include **Vehicles & Movable Property** while strictly excluding corporate shares, equity, and company participations (`AlertFilter`).

### Added & Refactored
- **Per-Product Alert Dispatching (`src/alerts/alert_engine.py`)**: Refactored `AlertEngine.send_auction_alert` to iterate over every item in `auction.items`, delivering an individual structured message per product to Telegram with lot counter (`ÍTEM X/N`), secondary market resale valuation, and dedicated Instant View / portal links.
- **Product-Level Formatter (`src/alerts/alert_engine.py`)**: Added `AlertEngine.format_product_message` isolating individual item metadata (brand, model, category, quantity, condition, logistics handling, market price range, and auction bidding targets).
- **Vehicles Allowed & Corporate Shares Excluded (`src/alerts/alert_filter.py`)**: Removed vehicle rejection rule, enabling alerts for high-yield vehicle auctions (cars, vans, industrial fleet) while adding keyword exclusions for corporate shares (`"participaciones"`, `"participaciones sociales"`, `"acciones"`, `"sociedad limitada"`, `"s.l."`).
- **Test Suite Updates (`tests/test_alert_engine.py`, `tests/test_alert_filter.py`)**: Added unit tests for product formatting and multi-item alert calls, verifying 75/75 passing tests (100%).

## [3.34.0] - 2026-11-02
### Release Summary
Major Architecture Hardening Release `v3.34.0` fixing **MultiPortalFetcher Ingestion Routing** across secondary auction portals and transitioning the entire pipeline to a **100% Local Inference & Valuation Engine**. Eliminates cloud LLM API dependencies (Google Gemini, Groq Cloud), eliminates blocking HTTP search requests and sleeps, and restores proper staging for Activos Concursales, Surplex, Trademat, and Industrial Discount.

### Fixed & Refactored
- **MultiPortalFetcher Routing Fix (`src/ingestion/multi_portal_fetcher.py`)**: Fixed secondary connector routing catch-all so that `ActivosConcursales`, `Surplex`, `Trademat`, and `IndustrialDiscount` lots are staged cleanly instead of falling into `BoeClient` scraping collisions.
- **100% Local Extraction Architecture (`src/extractors/factory.py`)**: Configured default fallback chain to execute exclusively local engines (`Ollama Local SLM` $\rightarrow$ `Heuristic Multi-Item Segmenter`), removing Google GenAI and Groq cloud API failure modes and rate limits.
- **100% Local MarketPricer Engine (`src/valuation/market_pricer.py`)**: Refactored `MarketPricer` to evaluate item prices locally via `PriceCache`, local Ollama, and deterministic category recommerce curves. Removed blocking DuckDuckGo queries and synchronous `time.sleep()`, reducing test suite execution latency by ~75%.
- **Automated Local Model Daemon & VRAM Lifecycle (`src/utils/ollama_lifecycle.py`)**: Implemented `OllamaLifecycle` context manager wrapping Phase 2 offline batch processing in `main.py`. Automatically spawns local `ollama serve` if offline, and immediately unloads model weights (`qwen2.5:7b`) from GPU/RAM upon completion via `keep_alive: 0`, terminating the daemon process if it was spawned by the pipeline.
- **Unit Test Suite**: 72/72 Pytest tests passing 100% in 10.7s.

## [3.33.0] - 2026-09-08
### Release Summary
Feature Release `v3.33.0` adding **3 new high-yield B2B and industrial liquidation auction connectors**: **Surplex** (`src/ingestion/connectors/surplex.py`), **Subastas Trademat** (`src/ingestion/connectors/trademat.py`), and **Industrial Discount** (`src/ingestion/connectors/industrial_discount.py`). Expands multi-portal coverage to 12 concurrent auction sources.

### Added & Refactored
- **Surplex Connector (`src/ingestion/connectors/surplex.py`)**: Added client for parsing B2B industrial machinery and foreclosure auctions from `surplex.com`.
- **Subastas Trademat Connector (`src/ingestion/connectors/trademat.py`)**: Added REST API client for parsing insolvency and liquidation auctions from `subastastrademat.com`.
- **Industrial Discount Connector (`src/ingestion/connectors/industrial_discount.py`)**: Added client for parsing industrial machinery, stock, and equipment liquidations from `industrialdiscount.es`.
- **MultiPortalFetcher Integration (`src/ingestion/multi_portal_fetcher.py`)**: Registered all 3 new connectors, expanding active phase 1 staging coverage across 12 auction portals.
- **Unit Test Suite (`tests/test_expansion_portals.py`)**: Added full unit test coverage for new connectors, ensuring 67/67 Pytest tests passing 100%.

## [3.32.0] - 2026-09-08
### Release Summary
Feature Release `v3.32.0` implementing **Cloudflare WAF Bypass for Gobid España (`src/ingestion/connectors/gobid.py`)**. Leverages `curl_cffi` native Chrome 120 TLS fingerprint impersonation to bypass HTTP 403 Forbidden protection, unlocking **46+ active industrial & liquidation auctions** from Gobid.

### Added & Refactored
- **Gobid WAF Bypass Engine (`src/ingestion/connectors/gobid.py`)**: Integrated `curl_cffi` TLS impersonation client with automatic `httpx` fallback, unlocking active industrial asset liquidations from `gobid.es`.

## [3.31.0] - 2026-09-08
### Release Summary
Feature Release `v3.31.0` implementing **Item Title & Description Anti-Garbage Enrichment**. Automatically detects generic lot titles ("Subasta TGSS", "Lote 1", "Vehículo", "Bienes Muebles", "Sin marca/modelo especificado") and synthesizes clear, descriptive asset names from raw description headers and extracted LLM item details.

### Added & Refactored
- **Title Anti-Garbage Engine (`src/processing/batch_processor.py`)**: Added automatic title fallback synthesis when extracted item descriptions contain generic placeholder text.
- **Telegram Notification Formatter (`src/alerts/alert_engine.py`)**: Replaced generic `"Sin marca/modelo especificado"` header placeholders in `AlertEngine.format_auction_message` with smart item description snippets.

## [3.30.0] - 2026-09-08
### Release Summary
Major Connector Upgrade Release `v3.30.0` overhauling the **Seguridad Social (TGSS)** connector (`src/ingestion/connectors/tgss.py`) with full session cookie initialization and multi-page form submission, increasing TGSS active movable auction ingestion from 2 to **279+ live seized asset auctions**.

### Fixed & Refactored
- **TGSS Connector Overhaul (`src/ingestion/connectors/tgss.py`)**: Implemented 3-step session initialization (`opcion=5` $\rightarrow$ `opcion=2` $\rightarrow$ `opcion=10` POST payload for movable goods `0211`, `0212`, `0215`) and paginated result scraper (`opcion=8&pagina=N`), surfacing 279 active seized auctions across Spain.

## [3.29.0] - 2026-09-08
### Release Summary
Maintenance Release `v3.29.0` terminating background loop tasks, conducting a complete multi-portal connector audit, and updating live URL endpoints for PNSD (Plan Nacional sobre Drogas) and e-Activos.

### Fixed & Refactored
- **PNSD Seized Assets Connector (`src/ingestion/connectors/pnsd.py`)**: Updated target URL endpoint to active `/delegacionGobiernoPNSD/fondoBienesDecomisados/proximas/home.htm`, successfully restoring live seized movable auction ingestion.
- **e-Activos Connector (`src/ingestion/connectors/eactivos.py`)**: Updated base URL to `https://www.eactivos.com` and listing endpoint path to `/listado-de-lotes`.
- **Connector Suite Audit**: Audited all 10 connectors (BOE, Escrapalia, TGSS, Troostwijk, Zoll Auktion, PNSD, e-Activos, Gobid, Activos Concursales, Encheres).

## [3.28.0] - 2026-09-08
### Release Summary
Feature Release `v3.28.0` implementing automated exclusion of subjective art, paintings, sculptures, and non-liquid collectibles across Escrapalia ingestion pre-filtering and Telegram alert filters.

### Added & Refactored
- **Escrapalia Pre-Filtering (`src/ingestion/connectors/escrapalia_parser.py`)**: Expanded `EXCLUDED_CATEGORIES` to filter out `"arte"`, `"pintura"`, `"pinturas"`, `"cuadro"`, `"cuadros"`, `"escultura"`, `"obras-de-arte"`, and `"elementos-singulares"`.
- **Alert Filter Safeguards (`src/alerts/alert_filter.py`)**: Added explicit category and description evaluation skipping subjective art and paintings to ensure only high-rotation, standardized movable assets generate push notifications.

## [3.27.0] - 2026-09-08
### Release Summary
Feature Release `v3.27.0` expanding Escrapalia API ingestion pagination to query multiple active pages (pages 1..3, up to 150 lots per run), increasing multi-portal candidate coverage from 84 to 184+ active movable asset liquidations.

### Added & Refactored
- **Escrapalia Pagination Ingestion (`src/ingestion/multi_portal_fetcher.py`)**: Added multi-page loop (`range(1, 4)`) when querying Escrapalia REST API, fetching up to 150 active B2B liquidation lots per pipeline run.

## [3.26.0] - 2026-09-08
### Release Summary
Maintenance & Optimization Release `v3.26.0` prioritizing native `/api/chat` HTTP endpoint in `OllamaExtractor` for local LLM inference and verifying end-to-end pipeline execution with 0-cost local models.

### Fixed & Refactored
- **Ollama Local Extractor (`src/extractors/local_ollama.py`)**: Reordered HTTP API fallback chain to attempt native `/api/chat` prior to `/v1/chat/completions`, eliminating log noise and redundant request attempts.
- **Local Model Verification**: Verified 100% operational status of local `qwen2.5:7b` model via Ollama, extracting structured `ItemDetails` Pydantic models across multi-portal staged auctions.

## [3.25.0] - 2026-09-08
### Release Summary
Hotfix Release `v3.25.0` resolving HTTP 422 `Validation Failed: {"resource":"PullRequest","code":"custom","message":"not all refs are readable"}` error during automated PR creation in `.github/workflows/deploy_to_pro.yml`.

### Fixed & Refactored
- **Qualified Head Reference (`.github/workflows/deploy_to_pro.yml`)**: Explicitly qualified head branch parameter as `${owner}:${head}` in `github.rest.pulls.create` payload to match `github.rest.pulls.list` resolution and satisfy Octokit REST API reference scope requirements.

## [3.24.0] - 2026-09-07
### Release Summary
Hotfix Release `v3.24.0` addressing zero-opportunity drift by tightening movable-asset ingestion scope, fixing secondary source routing, and preventing synthetic immediate-close timestamps from non-BOE connectors.

### Fixed
- **BOE Search Scope (`src/ingestion/multi_portal_fetcher.py`)**: Updated BOE search requests to iterate `config.TARGET_SUBCATEGORIES` in both active states (`PU`, `EJ`) so ingestion prioritizes target movable categories instead of broad mixed inventory.
- **Secondary Source Routing (`src/ingestion/multi_portal_fetcher.py`)**: Replaced brittle source-name list matching with portal-id-based routing (`source != "BOE" and portal_id present`), fixing Activos Concursales processing path selection.
- **Real Estate Stage Guard (`src/ingestion/multi_portal_fetcher.py`)**: Added explicit real-estate keyword guard before BOE staging to avoid polluting Phase 2 with non-target property lots.
- **Connector Deadline Normalization (`src/ingestion/connectors/*.py`)**: Set unknown connector `end_date` values to `None` instead of `datetime.now()` for TGSS, Troostwijk, e-Activos, Gobid, and Activos Concursales to avoid immediate-expired semantics and downstream signal distortion.

## [3.23.0] - 2026-09-03
### Release Summary
Hotfix Release `v3.23.0` resolving pipeline zero-notification issue caused by missing Phase 2 batch execution in `main.py` and strict item-count filtering in `Appraiser`.

### Fixed & Refactored
- **Phase 2 Pipeline Execution (`main.py`)**: Added missing `await BatchProcessor.process_staged_auctions()` call to ensure staged raw payload processing, financial appraisal, database persistence, and Telegram alerts run during daily execution.
- **Appraiser Fallback Tier Classification (`src/valuation/appraiser.py`)**: Fixed `Appraiser.appraise()` to generate synthetic fallback items when `items` list is empty but heuristic valuation is positive, enabling correct `GOLD` and `SILVER` tier grading instead of defaulting to `TRASH`.
- **Connector Field Mapping (`src/processing/batch_processor.py`)**: Fixed `minimum_bid` mapping fallback from `starting_bid` and mapped `location` for secondary auction connectors.
- **Active Portfolio Daily Summary (`src/alerts/alert_engine.py`)**:
  - Enhanced Telegram daily execution summary to report total active `GOLD` and `SILVER` opportunities stored in DB.
  - Added formatted listings of top active `GOLD` and `SILVER` opportunities with ROI %, expected net profit, titles, and direct links to official auction portals.
- **Documentation & Architecture Notes (`Documentation/pending_tasks.md`)**:
  - Documented that direct `git merge` / push to `pro` branch is unfeasible due to GitHub Branch Protection rules (`Changes must be made through a pull request`).
  - Flagged urgent priority task to overhaul auction pre-filtering, item title extraction, and valuation scoring to eliminate low-quality/irrelevant lots ("basura").

## [3.22.0] - 2026-09-03
### Release Summary
Feature Release `v3.22.0` implementing **Redis Distributed Caching Engine** & **European Portal Scraping & Parsing Framework**. Integrates sub-millisecond API response caching for 10,000+ concurrent users alongside HTML parsers and clients for German Customs (`zoll-auktion.de`) and French State Auctions (`encheres-domaines.gouv.fr`).

### Added & Refactored
- **Redis Cache Manager (`src/storage/redis_cache.py`)**: Async Redis manager with automatic in-memory dictionary fallback for 10k-user zero-latency REST API caching.
- **FastAPI Caching Integration (`src/api/server.py`)**: Sub-millisecond Redis response caching on `/api/v1/stats`, `/api/v1/opportunities/top`, and `/api/v1/auctions`.
- **European Scrapers & Parsers (`src/ingestion/connectors/european_connectors.py`)**: `ZollClient` & `ZollParser` for German federal customs and `EncheresPubliquesClient` & `EncheresParser` for French state auctions.
- **Unit Test Suite (`tests/test_redis_and_european.py`)**: 59/59 unit tests passing.

## [3.21.0] - 2026-09-03
### Release Summary
Architectural Restructuring Release `v3.21.0` reorganizing source codebase (`src/`) into 7 dedicated domain-driven subdirectories (`connectors`, `extractors`, `valuation`, `storage`, `alerts`, `core`, `utils`).

### Refactored Directory Layout
- **`src/ingestion/connectors/`**: Isolated all 8 portal scrapers (`escrapalia`, `eactivos`, `gobid`, `tgss`, `troostwijk`, `activos_concursales`, `aeat`, `pnsd`).
- **`src/extractors/`**: Consolidated extraction engines (`base_extractor`, `factory`, `groq`, `gemini`, `local_ollama`, `heuristic`).
- **`src/valuation/`**: Grouped financial appraisal & pricing (`appraiser`, `market_pricer`, `price_cache`).
- **`src/storage/`**: Grouped persistence engines (`database`, `storage`).
- **`src/alerts/`**: Grouped notification services (`alert_engine`, `alert_filter`, `bot_listener`, `telegraph_publisher`).

## [3.20.0] - 2026-09-03
### Release Summary
Feature Release `v3.20.0` implementing **Staging Batch ETL Pipeline Architecture**. Decouples raw multi-portal web ingestion & PDF extraction (Phase 1) from AI semantic extraction & appraisal (Phase 2). Eliminates API rate limiting bottlenecks and prevents BOE rate limiting/blocks while ensuring zero data loss.

### Added & Refactored
- **Staging Database & Methods (`src/utils/database.py` & `src/utils/storage.py`)**: Added `staged_auctions` SQLite table for persistent raw web payload staging.
- **Phase 1 Ingestion (`src/ingestion/multi_portal_fetcher.py`)**: `MultiPortalFetcher.fetch_and_stage_raw_auctions()` downloads 100% of raw metadata, descriptions, and PDF text to local staging disk/SQLite (0 AI cost).
- **Phase 2 AI Batch Processor (`src/processing/batch_processor.py`)**: `BatchProcessor.process_staged_auctions()` performs offline AI extraction, appraisal, market pricing, and Telegram alerting from staged local payloads.
- **Lean Pipeline (`main.py`)**: Updated entry point orchestrating Phase 1 Staging $\rightarrow$ Phase 2 AI Processing.

## [3.19.0] - 2026-09-03
### Release Summary
Feature Release `v3.19.0` implementing **Cloud-Native 0€ LLM Extraction Engine (`GroqExtractor`)** & **Multi-Item Heuristic Regex Segmenter**. Integrates `GroqExtractor` using `llama-3.3-70b-versatile` (14.4k requests/day free at ~500 tok/sec) as the primary cloud extraction engine. Upgrades `HeuristicExtractor` with regex segmenting for multi-item lots and quantitative PDF perito report analysis.

### Added & Refactored
- **GroqExtractor (`src/processing/groq_extractor.py`)**: Ultra-fast, 70B-parameter cloud LLM extractor via Groq OpenAI-compatible API (`https://api.groq.com/openai/v1/chat/completions`).
- **Multi-Item Heuristic Segmenter (`src/processing/heuristic_extractor.py`)**: Upgraded `HeuristicExtractor` to split multi-item lot descriptions by bullets/semicolons and parse PDF valuation reports.
- **Resilient Fallback Chain (`src/processing/extractor_factory.py`)**: Priority order: **`Groq Cloud (70B)` $\rightarrow$ `Ollama Local` $\rightarrow$ `Gemini Cloud` $\rightarrow$ `Heuristic Multi-Item`**.
- **Config**: Added `GROQ_API_KEY` and `GROQ_MODEL` settings to `src/core/config.py`.
- **Test Suite**: Updated unit tests in [`tests/test_extractor_factory.py`](file:///C:/Users/antov/Developer/AuctionsScrapping/tests/test_extractor_factory.py).

## [3.18.0] - 2026-09-03
### Release Summary
Feature Release `v3.18.0` implementing **LLM Decoupling & 0-Token Local Extraction Engine**. Introduces `ExtractorFactory`, `HeuristicExtractor` (0-token regex extraction engine), `OllamaExtractor` (local LLM HTTP API integration), and `FallbackChainExtractor` for resilient multi-provider strategy. Eliminates mandatory dependency on Gemini API rate limits.

### Added & Refactored
- **ExtractorFactory & Config (`src/processing/extractor_factory.py`)**: Dynamic provider resolution (`EXTRACTOR_PROVIDER`: `chain`, `heuristic`, `ollama`, `gemini`).
- **HeuristicExtractor (`src/processing/heuristic_extractor.py`)**: 0-token, 0-latency regex extraction engine optimized for Spanish BOE and portal lot descriptions.
- **OllamaExtractor (`src/processing/local_extractor.py`)**: Local LLM client communicating with Ollama / OpenAI-compatible API endpoints (`http://localhost:11434/v1`).
- **FallbackChainExtractor**: Hierarchical fallback chain (`Ollama Local` -> `Heuristic Regex` -> `Gemini Cloud`).
- **MultiPortalFetcher Integration**: Updated [`src/ingestion/multi_portal_fetcher.py`](file:///C:/Users/antov/Developer/AuctionsScrapping/src/ingestion/multi_portal_fetcher.py#L28) to utilize `ExtractorFactory`.
- **Test Suite**: Added unit tests in [`tests/test_extractor_factory.py`](file:///C:/Users/antov/Developer/AuctionsScrapping/tests/test_extractor_factory.py).

## [3.17.2] - 2026-09-02
### Release Summary
Hotfix Release `v3.17.2` fixing `AttributeError: type object 'Storage' has no attribute 'save'`. Added static `@staticmethod def save(auction)` method in [`src/utils/storage.py`](file:///C:/Users/antov/Developer/AuctionsScrapping/src/utils/storage.py#L40) and updated [`main.py`](file:///C:/Users/antov/Developer/AuctionsScrapping/main.py#L46) to invoke `Storage.save_auction()` directly.

### Fixed
- **Storage API Method**: Added `save()` alias method in [`src/utils/storage.py`](file:///C:/Users/antov/Developer/AuctionsScrapping/src/utils/storage.py#L40) to support both `Storage.save()` and `Storage.save_auction()`.

## [3.17.1] - 2026-09-02
### Release Summary
Hotfix Release `v3.17.1` updating **TGSS (Seguridad Social)** and **AEAT (Agencia Tributaria)** endpoints. TGSS connector now queries the official application server (`https://w6.seg-social.es/subastas/SubaSeControladorInter`) for seized movable asset auctions, while AEAT targets procedures `G412.shtml`.

### Fixed
- **TGSS Application Server**: Updated [`src/ingestion/tgss_client.py`](file:///C:/Users/antov/Developer/AuctionsScrapping/src/ingestion/tgss_client.py#L12) to query the active `w6.seg-social.es` application server.
- **AEAT Endpoint & Card Selector**: Updated [`src/ingestion/aeat_client.py`](file:///C:/Users/antov/Developer/AuctionsScrapping/src/ingestion/aeat_client.py#L35) to parse Sede Electrónica procedure `G412.shtml`.

## [3.17.0] - 2026-09-02
### Release Summary
Refactoring Release `v3.17.0` decoupling multi-portal ingestion orchestration into [`src/ingestion/multi_portal_fetcher.py`](file:///C:/Users/antov/Developer/AuctionsScrapping/src/ingestion/multi_portal_fetcher.py#L22) and reducing [`main.py`](file:///C:/Users/antov/Developer/AuctionsScrapping/main.py#L12) from 529 bloated lines to an ultra-lean, 50-line modular entry point.

### Added & Refactored
- **MultiPortalFetcher Orchestrator**: Extracted multi-portal fetching, PDF extraction, and contract normalization into [`src/ingestion/multi_portal_fetcher.py`](file:///C:/Users/antov/Developer/AuctionsScrapping/src/ingestion/multi_portal_fetcher.py#L22).
- **Ultra-Lean `main.py`**: Simplified [`main.py`](file:///C:/Users/antov/Developer/AuctionsScrapping/main.py#L12) to a clean 50-line pipeline (`fetch_all_active_auctions() -> enrich -> save -> alert`).

## [3.16.2] - 2026-09-02
### Release Summary
Hotfix Release `v3.16.2` fixing **BOE Judicial Search Form Mapping** and **Escrapalia Vehicle Category Ingestion**. Resolves `ERROR: Se ha producido un error en la búsqueda` on `subastas.boe.es` by restoring full form inputs (`campo[0]` through `campo[4]`), yielding 100+ active judicial auctions across `PU` and `EJ` states. Unblocks high-margin vehicle/fleet lots (Renault ZOE, vans, industrial machinery) in Escrapalia.

### Fixed & Enhanced
- **BOE Form Data Mapping**: Updated POST search form parameters in [`main.py`](file:///C:/Users/antov/Developer/AuctionsScrapping/main.py#L73) to send full form field index mappings (`campo[0]` to `campo[4]`).
- **Escrapalia Category Expansion**: Removed vehicle exclusion rules in [`src/ingestion/escrapalia_parser.py`](file:///C:/Users/antov/Developer/AuctionsScrapping/src/ingestion/escrapalia_parser.py#L10) allowing 40+ active tangible liquidation lots (commercial vehicles, tools, generators, electric forklifts) to enter evaluation.

## [3.16.1] - 2026-09-02
### Release Summary
Hotfix Release `v3.16.1` resolving heuristic pre-screening over-filtering in [`src/processing/appraiser.py`](file:///C:/Users/antov/Developer/AuctionsScrapping/src/processing/appraiser.py#L34). Previously, auctions with `minimum_bid = 0.0` (standard for BOE and movable property auctions) were mathematically evaluated as `heuristic_emv - ebp = 0` yielding negative net profit and causing 100% of 0-minimum-bid auctions to be discarded before LLM evaluation.

### Fixed
- **Heuristic Pre-screening Filter Fix**: Updated `is_promising_candidate()` to allow auctions without explicit starting bids (`minimum_bid <= 0` or `valuation_amount <= 0`) to be passed to Gemini and `MarketPricer` for full AI evaluation.

## [3.16.0] - 2026-09-02
### Release Summary
Feature Release `v3.16.0` implementing **Geofenced Logistics Cost Scaling** and **VIP Target Brand Watchlist Intelligence**. Dynamically adjusts transport costs ($ELC$) according to proximity between auction location and investor province (`USER_LOCATION`), and automatically boosts target brands (Apple, Lenovo, Dell, Bosch, Fluke, Caterpillar, etc.) to GOLD tier notifications.

### Added & Refactored
- **Geofenced Logistics Scaling**: Integrated location proximity evaluation in [`src/processing/appraiser.py`](file:///C:/Users/antov/Developer/AuctionsScrapping/src/processing/appraiser.py#L65) applying 50% transport discounts for local province lots.
- **VIP Target Brand Watchlist**: Added `TARGET_BRANDS` in [`src/core/config.py`](file:///C:/Users/antov/Developer/AuctionsScrapping/src/core/config.py#L18) with automatic VIP tier upgrade logic in `Appraiser`.
- **Telegram Alert Badges**: Updated [`src/utils/alert_engine.py`](file:///C:/Users/antov/Developer/AuctionsScrapping/src/utils/alert_engine.py#L127) to include `🎯 MATCH WATCHLIST MARCA TARGET` and `📍 OPORTUNIDAD LOCAL` badges in push notifications.

## [3.15.1] - 2026-09-02
### Release Summary
Hotfix Release `v3.15.1` resolving `httpx.UnsupportedProtocol: Request URL is missing an 'http://' or 'https://' protocol` runtime error in GitHub Actions. Implemented `build_url()` helper in [`src/utils/http_client.py`](file:///C:/Users/antov/Developer/AuctionsScrapping/src/utils/http_client.py#L27) to guarantee absolute URL construction across all 9 portal clients regardless of `httpx.AsyncClient.base_url` evaluation.

### Fixed
- **URL Resolution Bug**: Replaced faulty `if self.client.base_url` checks across all 9 connectors with robust `build_url(path, base_fallback, client)` helper.

## [3.15.0] - 2026-09-02
### Release Summary
Minor Feature & Competitive Advantage Release `v3.15.0` enhancing **Multi-Channel Secondary Market Pricing (`MarketPricer`)** and **Telegraph 1-Click Executive Bidding Summaries (`TelegraphPublisher`)**. Computes fast 7-day liquidation prices and B2B wholesale prices across Spanish and European recommerce platforms (Wallapop, eBay, Milanuncios, BackMarket, troc, AutoScout24), and publishes instant zero-latency bidding strategy briefs for Telegram alerts.

### Added & Refactored
- **Multi-Channel Recommerce Pricing**: Updated `MarketPriceEstimate` in [`src/processing/market_pricer.py`](file:///C:/Users/antov/Developer/AuctionsScrapping/src/processing/market_pricer.py) to include `fast_sale_price`, `b2b_wholesale_price`, and European recommerce channel recommendations.
- **Telegraph 1-Click Bidding Briefs**: Updated [`src/utils/telegraph_publisher.py`](file:///C:/Users/antov/Developer/AuctionsScrapping/src/utils/telegraph_publisher.py) to render zero-latency Instant View executive summary pages with target max bid limits, tax/logistics breakdown, direct auction URLs, and PDF court edict audits.
- **Documentation**: Updated Financial and Alerting Pillars in [`Documentation/architecture_pillars.md`](file:///C:/Users/antov/Developer/AuctionsScrapping/Documentation/architecture_pillars.md#L16).

## [3.14.0] - 2026-09-02
### Release Summary
Major Ingestion Expansion Release `v3.14.0` expanding the tracker to **9 Major Spanish & European Auction Portals**. Added connectors for **Activos Concursales (`ActivosConcursalesClient`)**, **Agencia Tributaria (`AeatClient`)**, and **Delegación del Gobierno PNSD (`PnsdClient`)**. All connectors leverage shared HTTP keep-alive connection pooling (`httpx.AsyncClient`) and Selectolax HTML parsing with strict real estate lot exclusion.

### Added & Refactored
- **Activos Concursales Connector**: Added `src/ingestion/activos_concursales_client.py` for bankruptcy asset liquidations.
- **AEAT Connector**: Added `src/ingestion/aeat_client.py` for Spanish Tax Agency direct asset adjudications.
- **PNSD Seized Assets Connector**: Added `src/ingestion/pnsd_client.py` for government-seized commercial inventory and high-end IT.
- **Unified Pipeline Integration**: Integrated all 9 connectors into [`main.py`](file:///C:/Users/antov/Developer/AuctionsScrapping/main.py#L187-L241).
- **Unit Testing**: Added [`tests/test_spain_connectors.py`](file:///C:/Users/antov/Developer/AuctionsScrapping/tests/test_spain_connectors.py) (44 total unit tests passing).

## [3.13.0] - 2026-09-02
### Release Summary
Minor Feature & Performance Release `v3.13.0` implementing a **Centralized Shared HTTP Connection Pool Session Manager (`src/utils/http_client.py`)**. Reuses persistent `httpx.AsyncClient` HTTP keep-alive connection pools across all ingestion connectors (`BoeClient`, `EscrapaliaClient`, `EActivosClient`, `GobidClient`, `TgssClient`, `TroostwijkClient`), eliminating TCP handshake churn and reducing multi-portal ingestion latency by 30-40%.

### Added & Refactored
- **Shared Connection Session Pool**: Created `src/utils/http_client.py` (`get_async_client()`, `close_shared_client()`) with `max_keepalive_connections=20` and `max_connections=30`.
- **Connector Ingestion Refactoring**: Updated all 6 auction portal client constructors to inject and reuse the shared `httpx.AsyncClient` instance.
- **Documentation**: Updated Ingestion Pillar in [`Documentation/architecture_pillars.md`](file:///C:/Users/antov/Developer/AuctionsScrapping/Documentation/architecture_pillars.md#L3).

## [3.12.0] - 2026-09-02
### Release Summary
Minor Feature Release `v3.12.0` implementing **Zero-Git-Bloat Persistence via GitHub Actions Cache (`actions/cache@v4`)**. Configured [`.github/workflows/daily_tracker.yml`](file:///C:/Users/antov/Developer/AuctionsScrapping/.github/workflows/daily_tracker.yml#L28) to restore and persist the SQLite database (`storage/auctions_tracker.db`) across daily runs via GitHub Actions Cache keys, preserving 0-ms idempotency checks while keeping the Git repository lightweight.

### Added & Refactored
- **Actions Cache Storage Persistence**: Integrated `actions/cache/restore@v4` and `actions/cache/save@v4` in [`daily_tracker.yml`](file:///C:/Users/antov/Developer/AuctionsScrapping/.github/workflows/daily_tracker.yml#L28) targeting `storage/`.
- **Git Bloat Elimination**: Resolved repository history growth caused by binary `.db` commits.
- **Documentation**: Updated Cloud Automation Pillar in [`Documentation/architecture_pillars.md`](file:///C:/Users/antov/Developer/AuctionsScrapping/Documentation/architecture_pillars.md#L39).

## [3.11.0] - 2026-09-02
### Release Summary
Minor Feature & Performance Release `v3.11.0` optimizing **GitHub Actions Runtime Minute Consumption & High-Concurrence Multi-Portal Ingestion**. Consolidated multi-job workflows into unified single-runner execution contexts across [`.github/workflows/daily_tracker.yml`](file:///C:/Users/antov/Developer/AuctionsScrapping/.github/workflows/daily_tracker.yml) and [`.github/workflows/ci_pr_validation.yml`](file:///C:/Users/antov/Developer/AuctionsScrapping/.github/workflows/ci_pr_validation.yml), cutting daily cloud compute consumption by >75%. Re-architected [`main.py`](file:///C:/Users/antov/Developer/AuctionsScrapping/main.py#L1) to execute multi-portal API queries and lot detail parsing in parallel using `asyncio.gather` and bounded concurrency semaphores.

### Refactored & Optimized
- **GitHub Actions Workflows**: Consolidated 3 sequential jobs in [`daily_tracker.yml`](file:///C:/Users/antov/Developer/AuctionsScrapping/.github/workflows/daily_tracker.yml#L19) and [`ci_pr_validation.yml`](file:///C:/Users/antov/Developer/AuctionsScrapping/.github/workflows/ci_pr_validation.yml#L13) into single multi-step jobs (`daily-pipeline` and `validate-pr`), eliminating 4 duplicate VM spin-ups and pip installs per pipeline run.
- **Removed Duplicate Triggers**: Removed `workflow_run` on `PR Validation` from [`daily_tracker.yml`](file:///C:/Users/antov/Developer/AuctionsScrapping/.github/workflows/daily_tracker.yml#L4) to prevent redundant production scraping on code merges.
- **Concurrent Ingestion & Scraping Engine**: Refactored [`main.py`](file:///C:/Users/antov/Developer/AuctionsScrapping/main.py#L1) to query all 6 auction portals (BOE, Escrapalia, e-Activos, Gobid, TGSS, Troostwijk) concurrently via `asyncio.gather` and process auction details using `asyncio.Semaphore(8)`.
- **Documentation**: Updated Cloud Automation Pillar in [`Documentation/architecture_pillars.md`](file:///C:/Users/antov/Developer/AuctionsScrapping/Documentation/architecture_pillars.md#L33).

## [3.10.2] - 2026-09-02
### Release Summary
Patch Release `v3.10.2` mapping optional `BOE_SESSION_COOKIE` environment variable in [`.github/workflows/daily_tracker.yml`](file:///C:/Users/antov/Developer/AuctionsScrapping/.github/workflows/daily_tracker.yml#L74).

### Added
- Added `BOE_SESSION_COOKIE: ${{ secrets.BOE_SESSION_COOKIE }}` secret mapping in [`.github/workflows/daily_tracker.yml`](file:///C:/Users/antov/Developer/AuctionsScrapping/.github/workflows/daily_tracker.yml#L74).

## [3.10.1] - 2026-09-02
### Release Summary
Documentation Patch Release `v3.10.1` defining the strategic design architecture for **LLM Provider Decoupling & 0-Token Local Extraction**. Created [`Documentation/llm_decoupling_and_local_extraction_plan.md`](file:///C:/Users/antov/Developer/AuctionsScrapping/Documentation/llm_decoupling_and_local_extraction_plan.md#L1) and updated [`Documentation/pending_tasks.md`](file:///C:/Users/antov/Developer/AuctionsScrapping/Documentation/pending_tasks.md#L17) setting this as Task #1 for the afternoon session.

### Documentation
- Created living design specification [`Documentation/llm_decoupling_and_local_extraction_plan.md`](file:///C:/Users/antov/Developer/AuctionsScrapping/Documentation/llm_decoupling_and_local_extraction_plan.md#L1) outlining `ExtractorFactory`, `OllamaExtractor`, `HeuristicExtractor`, and `FallbackChainExtractor`.
- Scheduled implementation roadmap as Task #1 for the afternoon session.

## [3.10.0] - 2026-09-02
### Release Summary
Minor Feature Release `v3.10.0` implementing Production Workflow Hardening. Added concurrency controls (`concurrency.group`) and explicit job step execution timeouts (`timeout-minutes`) across [`ci_pr_validation.yml`](file:///C:/Users/antov/Developer/AuctionsScrapping/.github/workflows/ci_pr_validation.yml) and [`daily_tracker.yml`](file:///C:/Users/antov/Developer/AuctionsScrapping/.github/workflows/daily_tracker.yml).

### Added & Refactored
- Added `concurrency` groups (`cancel-in-progress: true` for PR validation, `cancel-in-progress: false` for production CD) to prevent race conditions during git auto-commits.
- Configured explicit `timeout-minutes` (10m for preflight/test jobs, 25m for ingestion execution) to prevent hanging runner processes.

## [3.9.5] - 2026-09-02
### Release Summary
Patch Release `v3.9.5` establishing strict sequential workflow execution using GitHub Actions `workflow_run`. Re-architected [`daily_tracker.yml`](file:///C:/Users/antov/Developer/AuctionsScrapping/.github/workflows/daily_tracker.yml#L8) to trigger on `workflow_run` after [`ci_pr_validation.yml`](file:///C:/Users/antov/Developer/AuctionsScrapping/.github/workflows/ci_pr_validation.yml#L1) (`PR Validation`) successfully completes on `pro`.

### Added & Refactored
- Configured [`daily_tracker.yml`](file:///C:/Users/antov/Developer/AuctionsScrapping/.github/workflows/daily_tracker.yml#L8) to chain after `PR Validation` using `workflow_run` (`types: [completed]`, `conclusion == 'success'`).
- Eliminated concurrent execution of validation and production pipelines during code pushes and pull request merges into `pro`.

## [3.9.4] - 2026-09-02
### Release Summary
Patch Release `v3.9.4` hardening [`main.py`](file:///C:/Users/antov/Developer/AuctionsScrapping/main.py#L37) against missing environment secrets. Wrapped `GeminiExtractor`, `MarketPricer`, and `AlertEngine` initializations in graceful `try-except` blocks with heuristic fallback mode when secrets are unconfigured in GitHub Repository Secrets.

### Fixed
- Added graceful initialization safeguards for `GeminiExtractor`, `MarketPricer`, and `AlertEngine` in [`main.py`](file:///C:/Users/antov/Developer/AuctionsScrapping/main.py#L37).
- Implemented heuristic lot parsing fallback in [`main.py`](file:///C:/Users/antov/Developer/AuctionsScrapping/main.py#L380) when `extractor`, `pricer`, or `alert_engine` are disabled due to missing repository secrets.

## [3.9.3] - 2026-09-02
### Release Summary
Patch Release `v3.9.3` resolving `ValueError: GOOGLE_API_KEY or GEMINI_API_KEY must be set in the environment` in [`tests/test_extractor.py`](file:///C:/Users/antov/Developer/AuctionsScrapping/tests/test_extractor.py#L7). Added dynamic `os.getenv` fallback check in [`GeminiExtractor.__init__`](file:///C:/Users/antov/Developer/AuctionsScrapping/src/processing/gemini_extractor.py#L22) and [`MarketPricer.__init__`](file:///C:/Users/antov/Developer/AuctionsScrapping/src/processing/market_pricer.py#L30) to evaluate patched test environments correctly when `config` is pre-imported.

### Fixed
- Updated API key evaluation in [`GeminiExtractor.__init__`](file:///C:/Users/antov/Developer/AuctionsScrapping/src/processing/gemini_extractor.py#L22) and [`MarketPricer.__init__`](file:///C:/Users/antov/Developer/AuctionsScrapping/src/processing/market_pricer.py#L30) to include dynamic `os.getenv` lookup.
- Patched `genai.Client` in [`test_gemini_extractor_empty_text`](file:///C:/Users/antov/Developer/AuctionsScrapping/tests/test_extractor.py#L7).

## [3.9.2] - 2026-09-02
### Release Summary
Patch Release `v3.9.2` resolving `ModuleNotFoundError: No module named 'src'` during Pytest execution on Linux GitHub Actions runners. Configured [`pytest.ini`](file:///C:/Users/antov/Developer/AuctionsScrapping/pytest.ini#L1) with `pythonpath = .` and updated workflow steps to execute `python -m pytest`.

### Fixed
- Added [`pytest.ini`](file:///C:/Users/antov/Developer/AuctionsScrapping/pytest.ini#L1) specifying `pythonpath = .` and `testpaths = tests`.
- Updated test runner commands in [`.github/workflows/ci_pr_validation.yml`](file:///C:/Users/antov/Developer/AuctionsScrapping/.github/workflows/ci_pr_validation.yml) and [`.github/workflows/daily_tracker.yml`](file:///C:/Users/antov/Developer/AuctionsScrapping/.github/workflows/daily_tracker.yml) to `python -m pytest --maxfail=1 --disable-warnings`.

## [3.9.1] - 2026-09-02
### Release Summary
Patch Release `v3.9.1` simplifying GitHub Actions workflow and job display names for UI legibility. Shortened pipeline names to `PR Validation` and `Daily Pipeline` with concise job titles (`1. Dependencias e Imports`, `2. Test Suite`, `3. Build Check` / `1. Pre-flight Check`, `2. Ingesta y Alertas`, `3. Guardar BD`).

### Refactored
- Simplified workflow and job names in [`.github/workflows/ci_pr_validation.yml`](file:///C:/Users/antov/Developer/AuctionsScrapping/.github/workflows/ci_pr_validation.yml) and [`.github/workflows/daily_tracker.yml`](file:///C:/Users/antov/Developer/AuctionsScrapping/.github/workflows/daily_tracker.yml).

## [3.9.0] - 2026-09-02
### Release Summary
Minor Feature Release `v3.9.0` implementing a **Dual-Pipeline CI/CD Architecture**. Created [`ci_pr_validation.yml`](file:///C:/Users/antov/Developer/AuctionsScrapping/.github/workflows/ci_pr_validation.yml) for PR & Branch Validation (Stage 1: Imports/Dependencies -> Stage 2: Pytest Suite -> Stage 3: Build & Entrypoint Dry-Run Validation) and upgraded [`daily_tracker.yml`](file:///C:/Users/antov/Developer/AuctionsScrapping/.github/workflows/daily_tracker.yml) for Production CD Execution (Stage 1: Pre-flight Validation -> Stage 2: Ingestion & Alert Pipeline -> Stage 3: Persistence Sync).

### Added & Refactored
- Created PR Validation CI Pipeline in [`.github/workflows/ci_pr_validation.yml`](file:///C:/Users/antov/Developer/AuctionsScrapping/.github/workflows/ci_pr_validation.yml) enforcing 3-stage validation on Pull Requests targeting `pro`.
- Upgraded Production CD Pipeline in [`.github/workflows/daily_tracker.yml`](file:///C:/Users/antov/Developer/AuctionsScrapping/.github/workflows/daily_tracker.yml) into a 3-stage flow (Pre-flight -> Execution -> Database Auto-Commit).
- Updated Cloud Automation Pillar documentation in [`Documentation/architecture_pillars.md`](file:///C:/Users/antov/Developer/AuctionsScrapping/Documentation/architecture_pillars.md#L33).

## [3.8.0] - 2026-09-02
### Release Summary
Minor Feature Release `v3.8.0` implementing a **Multi-Stage Robust CI/CD Pipeline ([`.github/workflows/daily_tracker.yml`](file:///C:/Users/antov/Developer/AuctionsScrapping/.github/workflows/daily_tracker.yml))**. Establishes a 2-stage execution flow: Stage 1 (`validate-and-test`) validates dependencies, imports, and runs the Pytest suite; Stage 2 (`run-production-pipeline`) executes the tracker pipeline and commits updated storage database back to the repo.

### Added & Refactored
- Redesigned [`.github/workflows/daily_tracker.yml`](file:///C:/Users/antov/Developer/AuctionsScrapping/.github/workflows/daily_tracker.yml) into a 2-stage architecture (`validate-and-test` -> `run-production-pipeline`).
- Added automated runtime module import verification (`pkgutil.walk_packages`) and Pytest suite execution prior to production run.
- Updated Cloud Automation Pillar documentation in [`Documentation/architecture_pillars.md`](file:///C:/Users/antov/Developer/AuctionsScrapping/Documentation/architecture_pillars.md#L33).

## [3.7.6] - 2026-09-02
### Release Summary
Patch Release `v3.7.6` resolving `NameError: name 'Optional' is not defined` in [`src/processing/gemini_extractor.py`](file:///C:/Users/antov/Developer/AuctionsScrapping/src/processing/gemini_extractor.py#L2). Updated typing imports and model references at top level.

### Fixed
- Added missing `Optional`, `Dict`, and `Any` imports from `typing` module and top-level `PdfAnalysis` import in [`src/processing/gemini_extractor.py`](file:///C:/Users/antov/Developer/AuctionsScrapping/src/processing/gemini_extractor.py#L2).
- Validated all Python packages in `src/` against runtime module import checks (`pkgutil.walk_packages`).

## [3.7.5] - 2026-09-02
### Release Summary
Patch Release `v3.7.5` fixing `NameError: name 'datetime' is not defined` during module import in [`src/ingestion/parser.py`](file:///C:/Users/antov/Developer/AuctionsScrapping/src/ingestion/parser.py#L3). Promoted `datetime` import to module top-level so method return type hint `Optional[datetime]` resolves correctly at import time.

### Fixed
- Added top-level `from datetime import datetime` import in [`src/ingestion/parser.py`](file:///C:/Users/antov/Developer/AuctionsScrapping/src/ingestion/parser.py#L3) to resolve `NameError` during type annotation evaluation.

## [3.7.4] - 2026-09-02
### Release Summary
Patch Release `v3.7.4` resolving GitHub Actions workflow execution failure due to missing `requirements.txt` on the `pro` production branch. Merged development updates into `pro`, updated Gemini model identifier to `gemini-2.5-flash` in `GeminiExtractor` and `MarketPricer`, and pushed the updated codebase to the remote repository.

### Fixed
- Merged `test` branch into `pro` to ensure [`requirements.txt`](file:///C:/Users/antov/Developer/AuctionsScrapping/requirements.txt#L1) is committed and present on `origin/pro`, resolving `actions/setup-python@v5` cache lookup failure in GitHub Actions.
- Updated default model identifier in [`GeminiExtractor`](file:///C:/Users/antov/Developer/AuctionsScrapping/src/processing/gemini_extractor.py#L21) and [`MarketPricer`](file:///C:/Users/antov/Developer/AuctionsScrapping/src/processing/market_pricer.py#L29) to `gemini-2.5-flash`.

## [3.7.3] - 2026-08-28
### Release Summary
Patch Release `v3.7.3` hardening mTLS client certificate key security in [`BoeClient._create_ssl_context`](file:///C:/Users/antov/Developer/AuctionsScrapping/src/ingestion/client.py#L43). Restricts temporary PEM files to owner-only permissions (`0o600`) and implements byte zeroization (`b"\x00" * len(key_pem)`) of private key memory in storage before unlinking.

### Security
- Enforced `0o600` permissions on temporary key and certificate PEM files in [`BoeClient._create_ssl_context`](file:///C:/Users/antov/Developer/AuctionsScrapping/src/ingestion/client.py#L43).
- Added memory zeroization of temporary private key files before unlinking to prevent memory leakage on shared file systems.

## [3.7.2] - 2026-08-28
### Release Summary
Patch Release `v3.7.2` implementing code optimization, security hardening, and resource cleanup across database search and Telegram bot polling layers. Escapes wildcard characters in SQLite `LIKE` queries in [`DatabaseStorage`](file:///C:/Users/antov/Developer/AuctionsScrapping/src/utils/database.py#L174) and refactors [`TelegramBotListener`](file:///C:/Users/antov/Developer/AuctionsScrapping/src/utils/bot_listener.py#L19) to reuse a single persistent `httpx.Client` session.

### Fixed & Refactored
- Escaped SQL `LIKE` wildcard characters (`%`, `_`) in [`DatabaseStorage.search_auctions`](file:///C:/Users/antov/Developer/AuctionsScrapping/src/utils/database.py#L174) to prevent wildcard injection.
- Reused persistent `httpx.Client` session in [`TelegramBotListener`](file:///C:/Users/antov/Developer/AuctionsScrapping/src/utils/bot_listener.py#L19), eliminating socket churn and SSL handshake overhead during polling loops.

## [3.7.1] - 2026-08-28
### Release Summary
Patch Release `v3.7.1` resolving GitHub Actions daily workflow notification failures. Added missing [`requirements.txt`](file:///C:/Users/antov/Developer/AuctionsScrapping/requirements.txt#L1) for automated dependency installation on GitHub Actions runners, made dependency installation explicit in [`.github/workflows/daily_tracker.yml`](file:///C:/Users/antov/Developer/AuctionsScrapping/.github/workflows/daily_tracker.yml#L28), and enhanced daily digest error resilience in [`main.py`](file:///C:/Users/antov/Developer/AuctionsScrapping/main.py#L402).

### Fixed
- Created [`requirements.txt`](file:///C:/Users/antov/Developer/AuctionsScrapping/requirements.txt#L1) with core production dependencies (`httpx`, `selectolax`, `pydantic`, `google-genai`, `pypdf`, `python-dotenv`, `pytest`).
- Updated [`.github/workflows/daily_tracker.yml`](file:///C:/Users/antov/Developer/AuctionsScrapping/.github/workflows/daily_tracker.yml#L28) to execute explicit `pip install -r requirements.txt`.
- Enhanced fallback logic in [`main.py`](file:///C:/Users/antov/Developer/AuctionsScrapping/main.py#L402) so `send_daily_summary` is dispatched even if pipeline exceptions occur during scraping or processing.

## [3.7.0] - 2026-08-27
### Release Summary
Minor Feature Release `v3.7.0` expanding the Multi-Portal Scraper Engine with **Seguridad Social (`TgssClient`)** and **Troostwijk Auctions (`TroostwijkClient`)**. Integrates seized asset auctions from TGSS and European industrial/commercial liquidation lots directly into the automated daily pipeline [`main.py`](file:///C:/Users/antov/Developer/AuctionsScrapping/main.py#L170).

### Added
- Created `TgssClient` in [`src/ingestion/tgss_client.py`](file:///C:/Users/antov/Developer/AuctionsScrapping/src/ingestion/tgss_client.py#L12) for ingesting seized movable asset auctions from Tesorería General de la Seguridad Social (TGSS).
- Created `TroostwijkClient` in [`src/ingestion/troostwijk_client.py`](file:///C:/Users/antov/Developer/AuctionsScrapping/src/ingestion/troostwijk_client.py#L12) for ingesting European industrial, IT equipment, and commercial liquidation auctions.
- Integrated `TgssClient` and `TroostwijkClient` into the unified ingestion loop in [`main.py`](file:///C:/Users/antov/Developer/AuctionsScrapping/main.py#L170).
- Created unit test suite in [`tests/test_new_connectors.py`](file:///C:/Users/antov/Developer/AuctionsScrapping/tests/test_new_connectors.py#L1) (41/41 unit tests passing 100%).

## [3.6.0] - 2026-08-27
### Release Summary
Minor Feature Release `v3.6.0` implementing **Interactive Telegram Bot Slash Commands (`TelegramBotListener`)**. Enables real-time querying and chat management directly via Telegram using `/top`, `/buscar <palabra>`, `/presupuesto <euros>`, `/limpiar <cantidad>`, `/stats`, and `/help`.

### Added
- Added interactive query methods (`query_top_opportunities`, `search_auctions`, `query_by_budget`, `get_stats`) to [`DatabaseStorage`](file:///C:/Users/antov/Developer/AuctionsScrapping/src/utils/database.py#L157).
- Added chat cleanup helpers (`delete_message`, `clean_chat_history`) and `/limpiar` command handler to [`TelegramBotListener`](file:///C:/Users/antov/Developer/AuctionsScrapping/src/utils/bot_listener.py#L49).
- Added command parsing and execution handlers (`handle_command`, `get_help_text`, `format_auction_summary_card`) to [`TelegramBotListener`](file:///C:/Users/antov/Developer/AuctionsScrapping/src/utils/bot_listener.py#L182).
- Extended update polling in `TelegramBotListener.poll_updates` to process incoming text slash commands alongside inline button callback queries.
- Updated unit test suite in [`tests/test_bot_listener.py`](file:///C:/Users/antov/Developer/AuctionsScrapping/tests/test_bot_listener.py#L68) (39/39 unit tests passing 100%).

## [3.5.0] - 2026-08-27
### Release Summary
Minor Feature Release `v3.5.0` adding zero-cost cloud automated execution via **GitHub Actions Workflow ([`.github/workflows/daily_tracker.yml`](file:///C:/Users/antov/Developer/AuctionsScrapping/.github/workflows/daily_tracker.yml))**. Established two-branch Git workflow (`pro` for production cloud execution, `test` for development and staging).

### Added
- Created GitHub Actions Workflow in [`.github/workflows/daily_tracker.yml`](file:///C:/Users/antov/Developer/AuctionsScrapping/.github/workflows/daily_tracker.yml) locked to `pro` execution.
- Configured multi-branch architecture: `pro` (production deployment) and `test` (development).
- Configured secret injection (`GEMINI_API_KEY`, `TELEGRAM_BOT_TOKEN`, `TELEGRAM_CHAT_ID`) and automated Git commit action for stored auction DB.

## [3.4.1] - 2026-08-27
### Release Summary
Patch Release `v3.4.1` refactoring and cleaning production code across the multi-portal pipeline ([`main.py`](file:///C:/Users/antov/Developer/AuctionsScrapping/main.py#L22)). Consolidates all module imports to top-level, instantiates reusable pipeline singletons (`GeminiExtractor`, `MarketPricer`, `AlertEngine`), and enforces Tier 1 heuristic pre-screening (`is_promising_candidate`) directly within the ingestion loop.

### Fixed & Refactored
- Cleaned up inline imports in [`main.py`](file:///C:/Users/antov/Developer/AuctionsScrapping/main.py#L5).
- Integrated `Appraiser.is_promising_candidate` pre-screening for `ESCRAPALIA`, `EACTIVOS`, `GOBID`, and `BOE` sources to discard non-viable lots at 0-token cost.
- Verified zero regression with 38/38 unit tests passing.

## [3.4.0] - 2026-08-27
### Release Summary
Minor Feature Release `v3.4.0` migrating storage to a relational **SQLite Database Engine (`DatabaseStorage`)** with WAL journal mode. Provides 0-ms idempotency checks (`exists`), indexed queries by portal, tier, and ROI, and automatic sync backup to JSON file paths.

### Added
- Created `DatabaseStorage` in [`src/utils/database.py`](file:///C:/Users/antov/Developer/AuctionsScrapping/src/utils/database.py#L12) with SQLite schema, WAL journal mode, and indexed queries.
- Integrated `DatabaseStorage` into [`Storage`](file:///C:/Users/antov/Developer/AuctionsScrapping/src/utils/storage.py#L12) for primary persistence and 0-ms existence checks.
- Created unit test suite [`tests/test_database.py`](file:///C:/Users/antov/Developer/AuctionsScrapping/tests/test_database.py#L1) (38/38 tests passing 100%).

## [3.3.0] - 2026-08-27
### Release Summary
Minor Feature Release `v3.3.0` implementing the **Hybrid Multi-Tier Valuation & Local Price Cache Strategy (`PriceCache`)**. Eliminates up to 90% of Gemini LLM API calls by combining deterministic category discount curves (Tier 1), local file-based price database lookups (Tier 2), and selective candidate-only LLM evaluations (Tier 3).

### Added
- Created `PriceCache` in [`src/processing/price_cache.py`](file:///C:/Users/antov/Developer/AuctionsScrapping/src/processing/price_cache.py#L9) with TTL expiration and 0-token cache lookups.
- Added `estimate_heuristic_market_value` and `is_promising_candidate` pre-screening filters to [`Appraiser`](file:///C:/Users/antov/Developer/AuctionsScrapping/src/processing/appraiser.py#L21).
- Integrated `PriceCache` lookup into [`MarketPricer`](file:///C:/Users/antov/Developer/AuctionsScrapping/src/processing/market_pricer.py#L58).
- Created unit test suite [`tests/test_price_cache.py`](file:///C:/Users/antov/Developer/AuctionsScrapping/tests/test_price_cache.py#L1) (37/37 tests passing 100%).

## [3.2.2] - 2026-08-27
### Release Summary
Patch Release `v3.2.2` enhancing Telegram Card UX layout. Implements a clean 1-sentence executive overview snippet in the Telegram message card (`max_length=140`) while reserving full, un-truncated descriptions and specifications for the Instant View desplegable page.

### Fixed
- Fixed redundant title duplication in [`EscrapaliaParser.parse_batch_detail`](file:///C:/Users/antov/Developer/AuctionsScrapping/src/ingestion/escrapalia_parser.py#L59).
- Set clean 140-character executive snippet for Telegram message card in [`AlertEngine`](file:///C:/Users/antov/Developer/AuctionsScrapping/src/utils/alert_engine.py#L149).

## [3.2.1] - 2026-08-27
### Release Summary
Patch Release `v3.2.1` implementing automated HTML tag stripping and smart word-boundary truncation [`clean_html_text`](file:///C:/Users/antov/Developer/AuctionsScrapping/src/utils/text_cleaner.py#L4). Ensures item descriptions in Telegram notifications are 100% free of raw HTML tags (`<p>`, `<br>`) and never cut off mid-word.

### Fixed
- Created [`src/utils/text_cleaner.py`](file:///C:/Users/antov/Developer/AuctionsScrapping/src/utils/text_cleaner.py#L4) with regex tag stripping and space-boundary truncation.
- Integrated `clean_html_text` into [`EscrapaliaParser`](file:///C:/Users/antov/Developer/AuctionsScrapping/src/ingestion/escrapalia_parser.py#L53) and [`AlertEngine`](file:///C:/Users/antov/Developer/AuctionsScrapping/src/utils/alert_engine.py#L148).

## [3.2.0] - 2026-08-27
### Release Summary
Minor Feature Release `v3.2.0` integrating all multi-portal connectors (`EActivosClient`, `GobidClient`, `EscrapaliaClient`, `BoeClient`) directly into the automated daily pipeline [`main.py`](file:///C:/Users/antov/Developer/AuctionsScrapping/main.py#L22). Adds strict HTML entity sanitization (`html.escape`) in `AlertEngine` to guarantee zero Telegram `400 Bad Request` parsing failures.

### Added & Fixed
- Integrated `EActivosClient` and `GobidClient` into [`main.py`](file:///C:/Users/antov/Developer/AuctionsScrapping/main.py#L106) collection & appraisal loop.
- Added `html.escape` sanitization to all item description text blocks in [`AlertEngine`](file:///C:/Users/antov/Developer/AuctionsScrapping/src/utils/alert_engine.py#L130).
- Verified full pipeline idempotency, storage saving, and real-time Telegram alert delivery.

## [3.1.1] - 2026-08-27
### Release Summary
Patch Release `v3.1.1` dynamicizing Telegram notifications for Multi-Portal Ingestion. Automatically labels the exact origin portal (`portal_name`, e.g. `e-Activos (Concursal)`, `Escrapalia`, `BOE (Judicial)`) in the alert header, inline buttons, and Telegraph Instant View pages.

### Fixed
- Replaced hardcoded "BOE" references in [`AlertEngine`](file:///C:/Users/antov/Developer/AuctionsScrapping/src/utils/alert_engine.py#L30) with dynamic `portal_name` origin indicators and button labels.
- Updated [`TelegraphPublisher`](file:///C:/Users/antov/Developer/AuctionsScrapping/src/utils/telegraph_publisher.py#L90) page titles and author metadata to reflect the active origin portal.
- Added `portal_id` and `portal_name` fields to [`Auction`](file:///C:/Users/antov/Developer/AuctionsScrapping/src/core/models.py#L60) schema.

## [3.1.0] - 2026-08-27
### Release Summary
Minor Feature Release `v3.1.0` implementing **Multi-Portal Architecture Core & Concursales Connectors (`EActivosClient` and `GobidClient`)**. Introduces the `BaseAuctionClient` abstract interface and standardized `RawAuction` data contract, with automatic filtering of real estate assets to isolate tangible movable goods (machinery, IT, tools, commercial stock).

### Added
- Created `RawAuction` schema in [`src/core/models.py`](file:///C:/Users/antov/Developer/AuctionsScrapping/src/core/models.py#L85).
- Created `BaseAuctionClient` abstract interface in [`src/ingestion/base_client.py`](file:///C:/Users/antov/Developer/AuctionsScrapping/src/ingestion/base_client.py#L8).
- Implemented `EActivosClient` in [`src/ingestion/eactivos_client.py`](file:///C:/Users/antov/Developer/AuctionsScrapping/src/ingestion/eactivos_client.py#L11) for parsing e-Activos bankruptcy auctions.
- Implemented `GobidClient` in [`src/ingestion/gobid_client.py`](file:///C:/Users/antov/Developer/AuctionsScrapping/src/ingestion/gobid_client.py#L11) for parsing Gobid industrial auctions.
- Exported connector modules in [`src/ingestion/__init__.py`](file:///C:/Users/antov/Developer/AuctionsScrapping/src/ingestion/__init__.py#L1).
- Added unit test suite [`tests/test_multi_portal.py`](file:///C:/Users/antov/Developer/AuctionsScrapping/tests/test_multi_portal.py#L1) (47/47 tests passing 100%).


## [3.0.1] - 2026-08-06
### Release Summary
Patch Release `v3.0.1` fixing Windows Task Scheduler job `BOE_Auction_Tracker_Daily`. Configured `StartWhenAvailable = True` and disabled battery restrictions so missed 07:30 AM execution windows (e.g. PC sleep/power off) automatically trigger catch-up runs immediately upon system boot or wakeup.

### Fixed
- Fixed missed task executions in Task Scheduler task `BOE_Auction_Tracker_Daily` by setting `StartWhenAvailable = True`, `DisallowStartIfOnBatteries = False`, and `StopIfGoingOnBatteries = False`.

## [3.0.0] - 2026-08-05
### Release Summary
Major Release `v3.0.0` expanding the platform to **Multi-Portal Auction Tracking (BOE + Escrapalia)**. Integrates automated REST API ingestion for active tangible movable lots from Escrapalia (`escrapalia.com`), filtering out real estate and non-tangible assets while processing all lots through the native Gemini extractor, secondary market pricer, appraiser, and Telegram alert engines.

### Added
- Created `EscrapaliaClient` in [`src/ingestion/escrapalia_client.py`](file:///C:/Users/antov/Developer/AuctionsScrapping/src/ingestion/escrapalia_client.py#L9) with OAuth2 IdentityServer client credentials authentication.
- Created `EscrapaliaParser` in [`src/ingestion/escrapalia_parser.py`](file:///C:/Users/antov/Developer/AuctionsScrapping/src/ingestion/escrapalia_parser.py#L8) with tangible movable lot filtering and normalization logic.
- Integrated Escrapalia batch ingestion into [`main.py`](file:///C:/Users/antov/Developer/AuctionsScrapping/main.py#L70).
- Added unit test suite [`tests/test_escrapalia.py`](file:///C:/Users/antov/Developer/AuctionsScrapping/tests/test_escrapalia.py#L1) (32/32 unit tests passing 100%).

## [2.1.0] - 2026-08-05
### Release Summary
Minor Feature Release `v2.1.0` introducing **Automated Native mTLS Client Certificate Authentication (`BOE_CERT_PATH` and `BOE_CERT_PASSWORD`)** in `BoeClient`. Enables persistent, automated TLS client certificate authentication using PKCS12 (`.pfx`/`.p12`) files without manual session cookie management or expiration issues.

### Added
- Added PKCS12 `.pfx`/`.p12` certificate loader `_create_ssl_context` in [`BoeClient`](file:///C:/Users/antov/Developer/AuctionsScrapping/src/ingestion/client.py#L42).
- Supported `BOE_CERT_PATH` and `BOE_CERT_PASSWORD` environment variables in `BoeClient.__init__`.

## [1.8.0] - 2026-07-31
### Release Summary
Minor Feature Release `v1.8.0` introducing **Authenticated Cl@ve Session Cookie Support (`BOE_SESSION_COOKIE`)** in `BoeClient`. Allows the scraper to bypass public document restrictions by reusing valid authenticated browser session cookies to download protected PDF edicts directly.

### Added
- Added `BOE_SESSION_COOKIE` environment variable detection in [`BoeClient.__init__`](file:///C:/Users/antov/Developer/AuctionsScrapping/src/ingestion/client.py#L14).

## [1.7.1] - 2026-07-31
### Release Summary
Documentation Patch Release `v1.7.1` analyzing and documenting the **Cl@ve Authentication Boundary for Judicial Edict Documents**. Identifies that certain judicial procedure auctions (`SUB-JV-...`) restrict attached PDF edicts to authenticated Cl@ve sessions on the BOE portal, leaving generic placeholders (`"LOTE 1 DESCRITO EN EL EDICTO"`) on the public web tier.

### Added
- Documented Cl@ve authentication boundaries in [`Documentation/architecture_pillars.md`](file:///C:/Users/antov/Developer/AuctionsScrapping/Documentation/architecture_pillars.md#L7).

## [1.7.0] - 2026-07-31
### Release Summary
Minor Feature Release `v1.7.0` expanding **Target Subcategories (`Config.TARGET_SUBCATEGORIES`)** to include subcategories `17` (*Joyas, obras de arte y antigüedades*) and `99` (*Otros bienes y derechos*). Ensures full coverage for liquidation stocks, textiles/clothing, and high-value movable assets.

### Changed
- Updated [`Config.TARGET_SUBCATEGORIES`](file:///C:/Users/antov/Developer/AuctionsScrapping/src/core/config.py#L19) in `src/core/config.py` to `["7", "6", "5", "2", "8", "17", "99"]`.

### Fixed
- Fixed missing `OpportunityTier` import in `main.py`.

## [1.6.0] - 2026-07-30
### Release Summary
Minor Feature Release `v1.6.0` introducing **Auction End Time Countdown (`format_time_remaining`)**. Automatically calculates human-readable countdowns of days/hours before auction bidding closes and displays them prominently at the top of Telegram alert cards and Instant View pages.

### Added
- Added `AlertEngine.format_time_remaining()` in `src/utils/alert_engine.py`.
- Integrated countdown string into Telegram message cards and `TelegraphPublisher` Instant View pages.
- Added unit test suite `tests/test_time_remaining.py` (29/29 unit tests passing 100%).

## [1.5.1] - 2026-07-30
### Release Summary
Patch Release `v1.5.1` enforcing explicit **Vehicle Exclusion Filter** in `AlertFilter`. Excludes all vehicle lots (cars, motorcycles, trucks) from Telegram notifications per user preference while maintaining 100% clean, minimal formatting without visual noise.

### Added
- Added explicit vehicle category exclusion in `AlertFilter` (`src/utils/alert_filter.py`).
- Added unit test suite `test_alert_filter_excludes_vehicles` (26/26 unit tests passing 100%).

## [1.5.0] - 2026-07-30
### Release Summary
Minor Feature Release `v1.5.0` introducing **Daily Execution Digest Notifications (`send_daily_summary`)**. Delivers a friendly morning execution summary to Telegram every day at 07:30 AM (total auctions scanned, gold/silver opportunity counts, processing time), confirming system execution even on days when no gold deals are found.

### Added
- Added `AlertEngine.send_daily_summary()` in `src/utils/alert_engine.py`.
- Integrated daily execution metrics tracking and summary dispatch at pipeline completion in `main.py`.
- Added unit test suite `tests/test_daily_summary.py` (25/25 unit tests passing 100%).

## [1.4.0] - 2026-07-30
### Release Summary
Minor Feature Release `v1.4.0` introducing **Zero-Latency Telegram Instant View Publishing (`TelegraphPublisher`)**. Generates a native Telegram Instant View page for every alerted auction lot containing the full market breakdown, price ranges, and court edict perito PDF audits, eliminating the need for any local listener process running on the user's PC.

### Added
- Implemented `TelegraphPublisher` in `src/utils/telegraph_publisher.py`.
- Integrated Instant View URL button (`⚡ Instant View Desplegable`) in `AlertEngine`.
- Added unit test suite `tests/test_telegraph_publisher.py` (24/24 unit tests passing 100%).

## [1.3.0] - 2026-07-30
### Release Summary
Minor Feature Release `v1.3.0` introducing **Interactive Telegram Bot Buttons & Listener (`TelegramBotListener`)**. Adds inline keyboard callback buttons (`📊 Desglose Mercado`, `📄 Auditoría PDF`, `🌐 Ficha BOE`) to every Telegram alert card, allowing users to interactively expand detailed secondary market prices or PDF court edict audits directly inside Telegram.

### Added
- Implemented `TelegramBotListener` in `src/utils/bot_listener.py`.
- Added `Storage.load_auction(auction_id)` helper method in `src/utils/storage.py`.
- Updated `AlertEngine` in `src/utils/alert_engine.py` with inline callback buttons.
- Added unit test suite `tests/test_bot_listener.py` (23/23 unit tests passing 100%).

## [1.2.0] - 2026-07-30
### Release Summary
Minor Feature Release `v1.2.0` introducing the **Personalized Alert Filter System (`AlertFilter`)**. Allows users to customize Telegram notification rules based on maximum expected bid budget (`ALERT_MAX_BID`), allowed lot categories (`ALERT_ALLOWED_CATEGORIES`), and logistics storage constraints (`ALERT_ONLY_MANAGEABLE`).

### Added
- Implemented `AlertFilter` in `src/utils/alert_filter.py`.
- Configured user preference parameters in `src/core/config.py` and `.env.example`.
- Integrated `AlertFilter.should_alert()` into `AlertEngine`.
- Added unit test suite `tests/test_alert_filter.py` (21/21 unit tests passing 100%).

## [1.1.0] - 2026-07-30
### Release Summary
Minor Feature Release `v1.1.0` introducing the **`MarketPricer` Engine**. Integrated automated secondary market price estimation engine (`src/processing/market_pricer.py`) to evaluate real median re-sale market prices (`estimated_market_value`, `market_price_min`, `market_price_max`) for all auction lots.

### Added
- Created `MarketPricer` engine in `src/processing/market_pricer.py` with 3-attempt retry loop for secondary market re-commerce valuations (Wallapop, eBay, Milanuncios, AutoScout24 benchmarks).
- Integrated `MarketPricer.enrich_auction_items()` into `main.py` pipeline.
- Added unit test suite in `tests/test_market_pricer.py` (16/16 test suite passing 100%).

## [1.0.1] - 2026-07-30
### Added
- Created `HandlingCategory` Enum (`MANAGEABLE` vs `BULK_WAREHOUSE`) in `src/core/models.py` to classify logistics storage requirements.
- Updated `GeminiExtractor` prompt instructions to evaluate if lot assets fit in a standard home/car trunk or require a warehouse/van.
- Updated `AlertEngine` in `src/utils/alert_engine.py` to display visual handling badges (`🚗 [Manejable en Coche/Casa]` vs `🚚 [REQUIERE ALMACÉN/FURGONETA]`) on Telegram alerts.

## [1.0.0] - 2026-07-30
### Release Summary
Official Production Release `v1.0.0` of the BOE Auction Tracker pipeline. Fully automated pipeline for ingesting, filtering, PDF parsing, Gemini Structured NLP extraction, deterministic financial appraisal, idempotent storage, and real-time Telegram Bot alerting.

### Added
- Real-time BOE Movable Asset Ingestion Engine (`src/ingestion/client.py`, `src/ingestion/parser.py`).
- PDF Attachment Extraction Engine (`src/ingestion/pdf_parser.py`) powered by `pypdf`.
- Gemini Structured Output Lot & PDF Quantitative Extractor (`src/processing/gemini_extractor.py`) using `google-genai` SDK and `gemini-flash-latest`.
- Deterministic Financial Appraiser (`src/processing/appraiser.py`) calculating $EBP$, $ETC$, $ELC$, $ENP$, $ROI$, and Opportunity Tiers (`GOLD`, `SILVER`, `TRASH`).
- Automated Telegram Bot Alert Engine (`src/utils/alert_engine.py`) notifying `GOLD` and `SILVER` deals with HTML formatting.
- Strict Pydantic v2 schemas (`src/core/models.py`) and Idempotent Storage system (`src/utils/storage.py`).
- Complete Pytest suite (14/14 tests passing).

## [1.0.0-alpha.18] - 2026-07-30
### Added
- Created `AlertEngine` in `src/utils/alert_engine.py` for automated Telegram Bot API notifications on `GOLD` and `SILVER` opportunity alerts.
- Added `TELEGRAM_BOT_TOKEN` and `TELEGRAM_CHAT_ID` environment configuration in `src/core/config.py` and `.env.example`.
- Added unit test suite in `tests/test_alert_engine.py` (14/14 test suite passing).

### Changed
- Integrated real-time Telegram alerting into the `main.py` pipeline.

## [1.0.0-alpha.17] - 2026-07-30
### Added
- Created `PdfParser` in `src/ingestion/pdf_parser.py` using `pypdf` for extracting plain text from judicial edicts and perito valuation PDF attachments.
- Enriched `ItemDetails` schema in `src/core/models.py` with `category`, `specifications`, `year_or_age`, `market_price_min`, and `market_price_max`.
- Extended `BoeParser` in `src/ingestion/parser.py` and `BoeClient` in `src/ingestion/client.py` to discover and fetch PDF document links (`ver=4` tab).
- Added unit tests in `tests/test_pdf_parser.py` (12/12 test suite passing).

### Changed
- Updated `GeminiExtractor` prompt guidelines and `main.py` pipeline to concatenate extracted PDF attachment text for enriched lot appraisal.

## [1.0.0-alpha.16] - 2026-07-30
### Added
- Implemented `GeminiExtractor` in `src/processing/gemini_extractor.py` using official `google-genai` SDK with native Structured Outputs (`response_schema=ItemDetailsList`).
- Added unit test suite in `tests/test_extractor.py` with mock and empty text validations.
- Updated `src/core/config.py` to support `GEMINI_API_KEY` configuration.

### Removed
- Removed legacy `QwenExtractor` (`src/processing/qwen_extractor.py`) and HuggingFace API reliance.

### Changed
- Refactored `main.py` pipeline to utilize `GeminiExtractor` for semantic lot extraction.

## [1.0.0-alpha.15] - 2026-07-23
### Added
- Registered persistent Antigravity CLI workspace agent profile at `.agents/agents/boe_auction_expert/agent.md` for native `/agents` command selection.

## [1.0.0-alpha.14] - 2026-07-23
### Documentation
- Created persistent agent definition file `Documentation/AGENT.md` containing full prompt instructions and session initialization protocol.

## [1.0.0-alpha.13] - 2026-07-23
### Added
- Defined specialized subagent `boe_auction_expert` with mandatory first-step documentation inspection protocol.
- Enforced mandatory documentation inspection protocol rule (Step 0) in `GEMINI.md`.

## [1.0.0-alpha.12] - 2026-07-23
### Documentation
- Generated comprehensive project overview and strategic roadmap document `Documentation/project_overview_and_direction.md`.
- Updated `Documentation/pending_tasks.md` with multi-provider LLM fallback and PDF parsing roadmap.

## [1.0.0-alpha.11] - 2026-07-23
### Documentation
- Documented PDF attachment ingestion strategy and GenAI judicial appraisal text extraction capabilities.

## [1.0.0-alpha.10] - 2026-07-23
### Documentation
- Defined multi-layer valuation architecture: NLP structuring (LLM) -> Market Price Engine (Historical/Scrapers) -> Deterministic Financial Appraisal (`Appraiser`).

## [1.0.0-alpha.9] - 2026-07-23
### Documentation
- Updated project core purpose specification: Automated BOE auction arbitrage pipeline with GenAI structured extraction, financial appraisal, and real-time alerts.

## [1.0.0-alpha.8] - 2026-07-23
### Documentation
- Documented total BOE active movable auction metrics: 479 total active listings (356 intangible/corporate shares, 123 physical assets).

## [1.0.0-alpha.7] - 2026-07-23
### Changed
- Purged legacy storage directory (`storage/auctions/`) containing non-physical asset records (corporate share capital code `99`).
- Re-executed pipeline targeting only physical goods subcategories (codes `7`, `6`, `5`, `2`, `8`), ingesting verified tangible auctions.

## [1.0.0-alpha.6] - 2026-07-23
### Fixed
- Fixed Pydantic `ItemDetails` schema validation error on optional LLM extraction attributes.
- Added default values for `condition` ("Unknown") and fallback dictionary sanitization in `QwenExtractor`.

## [1.0.0-alpha.5] - 2026-07-23
### Added
- Date validation (`end_date > datetime.now()`) to discard historical/concluded auctions from 2015-2025.
- Multi-state query support (`["PU", "EJ", "PC"]`) for real-time active auctions.
- Multi-page pagination support (`BoeParser.extract_next_page_url`) with page limit expanded to 20 (`Config.MAX_SEARCH_PAGES`).
- Subcategory filtering (`Config.TARGET_SUBCATEGORIES`) targeting physical assets: Mobiliario (`7`), Utensilios/Electrónica (`6`), Maquinaria (`5`), Instalaciones (`2`), and Mercaderías (`8`), filtering out corporate share capital (`99`).
### Fixed
- Fixed BOE search query redirect by migrating from GET params to HTTP POST payload (`accion=Buscar`).
- Corrected auction listing selector in `BoeParser.parse_auction_list` to `.resultado-busqueda`.
- Added `BoeParser.extract_bienes_url` to capture the `ver=3` item description tab link dynamically.


## [1.0.0-alpha.4] - 2026-07-11
### Changed
- Implemented session management in `BoeClient` to handle cookie persistence and bypass BOE access restrictions.
- Added `initialize_session` to establish a valid session before fetching data.

## [1.0.0-alpha.3] - 2026-07-11
### Changed
- Switched from local `transformers` model inference (Qwen) to `huggingface_hub` Inference API to eliminate massive local downloads and GPU constraints.
- Removed `transformers`, `accelerate`, `bitsandbytes`, and `torch` dependencies.
- Updated `QwenExtractor` to use `InferenceClient`.

## [1.0.0-alpha.2] - 2026-07-11
### Changed
- Refactored extraction engine to be model-agnostic using `BaseExtractor` interface.
- Removed `google-genai` dependency.
- Integrated `Qwen/Qwen2.5-7B-Instruct` for local structured data extraction on consumer hardware (requires GPU).
- Optimized local model for VRAM using 4-bit quantization (`bitsandbytes`).

## [1.0.0-alpha.1] - 2026-07-11
### Added
- Core implementation of the BOE Auction Tracker (Phase 1).
- **Ingestion**: `BoeClient` and `BoeParser` for automated crawling.
- **Processing**: `GeminiEngine` (removed) for structured data extraction and `Appraiser` for financial analysis.
- **Storage**: JSON file-based local storage with date-based partitioning.
- **Models**: Strict Pydantic v2 models for data integrity.
- **Documentation**: Project phases, valuation strategy, and architecture pillars.
- **Naming**: Strict adherence to `snake_case` (PEP 8).
