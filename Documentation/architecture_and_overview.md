# BOE Auction Tracker - Master Architecture & Operational Guide (v1.1.0)

## Overview
**BOE Auction Tracker** is a production-grade automated pipeline designed for ingesting, filtering, parsing, structured AI extraction, live secondary market pricing, financial appraisal, logistics handling classification, and real-time Telegram alerting of high-rotation movable asset auctions (vehicles, electronics, tools, industrial equipment, commercial stock) published on the Spanish Official State Gazette (BOE) Auctions Portal (`https://subastas.boe.es`).

---

## High-Level Architecture & Pipeline Flow

```mermaid
flowchart TD
    A["BOE Portal (subastas.boe.es)"] -->|POST Search & Pagination| B["BoeClient & BoeParser"]
    B -->|Filter Active Auctions| C["Date & Idempotency Check"]
    C -->|Extract HTML & PDF Text| D["PdfParser (pypdf)"]
    D -->|Raw Lot & PDF Text| E["GeminiExtractor (google-genai)"]
    E -->|Extract Lot & Logistics HandlingCategory| E
    E -->|ItemDetails| F["MarketPricer (DuckDuckGo Live Search + LLM Synthesis)"]
    F -->|Live EMV & Min/Max Prices| G["Appraiser (Financial Engine)"]
    G -->|Opportunity Tier GOLD/SILVER| H["AlertEngine (Telegram Bot)"]
    G -->|Persist JSON| I["Storage System (storage/auctions/YYYY/MM/*.json)"]
    J["Windows Task Scheduler (07:30 AM WakeToRun)"] -->|Trigger run_daily.bat| A
```

---

## Core Component Modules

### 1. Ingestion Engine (`src/ingestion/`)
* **`BoeClient` (`client.py`)**: Asynchronous HTTP client using `httpx`. Manages session cookies (`PHPSESSID`), handles search POST payloads (`subastas_ava.php`), and fetches HTML tabs (`ver=1` General, `ver=3` Bienes, `ver=4` Documentos) as well as PDF binaries.
* **`BoeParser` (`parser.py`)**: Fast HTML parser using `selectolax` (Lexbor engine). Extracts auction IDs, minimum bids, valuation amounts, pagination links, and document URLs (`verDocumento.php`).
* **`PdfParser` (`pdf_parser.py`)**: Binary PDF extraction engine powered by `pypdf.PdfReader`. Converts attached court edicts and perito valuation reports into clean text blocks.

### 2. Processing & AI Engine (`src/processing/`)
* **`GeminiExtractor` (`gemini_extractor.py`)**: Structured NLP extraction engine using the official `google-genai` SDK and model `gemini-flash-latest`. Employs native Pydantic v2 `response_schema` to guarantee 100% structured JSON outputs:
  - **`extract_items()`**: Isolates distinct items, categories, brands, models, technical specs, manufacturing year, condition, and **Logistics `handling_type`** (`MANAGEABLE` vs `BULK_WAREHOUSE`).
  - **`analyze_pdf_text()`**: Extracts quantitative perito metrics (`hours_used`, `mileage_km`, `length_m`, `engine_hp`), physical condition score (`asset_condition_score`), operational state, identified defect lists, and risk factors.
* **`MarketPricer` (`market_pricer.py`)**: Hybrid live web search price estimation engine:
  - **`_fetch_live_web_snippets()`**: Performs live HTTP search queries to DuckDuckGo to extract active listing snippets from Wallapop, Milanuncios, and eBay in Spain.
  - **`estimate_market_price()`**: Synthesizes live web search snippets and secondary market benchmarks to determine real `estimated_market_value`, `market_price_min`, and `market_price_max`.
* **`Appraiser` (`appraiser.py`)**: Deterministic financial engine. Calculates:
  - **Expected Bid Price ($EBP$)**: $\max(\text{Minimum Bid}, \text{Court Valuation} \times 0.50)$
  - **Transaction Costs ($ETC$)**: $EBP \times 10\%$
  - **Logistics Costs ($ELC$)**: Standard tier based on asset liquidity ($20.00 € - 350.00 €$)
  - **Expected Net Profit ($ENP$)**: $\text{Estimated Market Value} - (EBP + ETC + ELC)$
  - **ROI ($ROI$)**: $\frac{ENP}{\text{Total Investment}} \times 100$
  - **Opportunity Tiers**: `GOLD`, `SILVER`, `TRASH`.

### 3. Alerting & Utilities (`src/utils/`)
* **`AlertEngine` (`alert_engine.py`)**: Real-time Telegram notification engine via `httpx`.
  - `send_auction_alert()`: Sends semantically structured HTML alert cards for `GOLD` and `SILVER` deals with visual logistics badges (`🚗`/`🚚`), auction end time countdowns (`⏳ Quedan X días Y horas`), and Telegram Instant View buttons.
  - `send_daily_summary()`: Sends a friendly 07:30 AM execution digest (total auctions scanned, GOLD/SILVER opportunity counts, processing duration) confirming system health every day.
* **`TelegraphPublisher` (`telegraph_publisher.py`)**: Zero-latency Telegram Instant View publisher module. Generates native instant view reading pages for auction market breakdowns and PDF court edict audits without requiring any local server/listener process running on the user's PC.
* **`AlertFilter` (`alert_filter.py`)**: User preference filter module. Evaluates auctions against user constraints (`ALERT_MAX_BID`, `ALERT_ALLOWED_CATEGORIES`) and explicitly excludes all vehicle lots (`Vehicles`/`Coches`).
* **`Storage` (`storage.py`)**: Local file-based storage manager. Saves validated JSON contracts to `storage/auctions/YYYY/MM/{auction_id}.json` and provides `load_auction()` for interactive retrieval.

### 4. Data Contracts (`src/core/models.py`)
* **`Auction`**: Primary schema containing auction status, financial fields, PDF audit metadata, `pdf_analysis`, `items`, and `valuation`.
* **`ItemDetails`**: Lot item specifications, category, brand, model, unit quantity, condition, market bounds (`estimated_market_value`, `market_price_min`, `market_price_max`), and `handling_type`.
* **`PdfAnalysis` & `QuantitativeMetric`**: Factual PDF appraisal parameters, defect arrays, risk factors, and quantitative metric lists.
* **`HandlingCategory`**: Logistics enum (`MANAGEABLE` vs `BULK_WAREHOUSE`).

---

## Daily Automation Setup (`run_daily.bat` & Task Scheduler)
* **Execution Script**: `run_daily.bat` writes execution logs to `logs/daily_runner.log`.
* **Windows Task Scheduler Job**: `BOE_Auction_Tracker_Daily` scheduled every day at **07:30 AM** with `WakeToRun` enabled (wakes PC from Sleep Mode).

---

## Configuration & Environment (`.env`)

```env
GOOGLE_API_KEY=your_gemini_api_key
TELEGRAM_BOT_TOKEN=8992265459:AAHPGjIq2A87XNZKBtHpIrETJVRZgU0JD84
TELEGRAM_CHAT_ID=1266986534
```

---

## Execution Guide

### Run Full Pipeline
To execute a live ingestion and alert sweep:
```powershell
.venv\Scripts\python main.py
```

### Run Test Suite
To verify system integrity (16 unit tests):
```powershell
.venv\Scripts\python -m pytest
```
