# Project Evolution Roadmap: BOE Auction Tracker

This document outlines the three-phase roadmap designed to transition the BOE Auction Tracker from a fast-bootstrap LLM-assisted prototype to a fully independent, low-cost local ML-driven production pipeline.

---

## Phase 1: Bootstrap & Structured Extraction (Current Phase)
*   **Goal**: Quick time-to-market, robust handling of erratic HTML, and creation of a structured dataset.
*   **Tech Stack**: `httpx` + `selectolax` + `pydantic` + `google-genai` (Gemini 2.5 Flash).
*   **Role of Gemini**: Extract unstructured text from movable property auctions into rigid schema-validated JSON. It acts as a semantic parser (not the final financial appraiser).
*   **Output**: Structured JSON records stored in `storage/auctions/{year}/{month}/{auction_id}.json`.

## Phase 2: Local Dataset Accumulation & Tagging
*   **Goal**: Build a highly specialized, clean dataset of Spanish judicial auctions of movable property.
*   **Process**: Every daily run adds raw HTML and parsed JSON outputs to local storage. 
*   **Feature Engineering**: Enrich records with actual outcomes (e.g., finalized prices, asset status) and manually correct valuations where necessary.
*   **Result**: A labeled dataset of 1,000+ structured records ready for machine learning.

## Phase 3: Custom Local ML Model & LLM Disintermediation
*   **Goal**: 100% offline, zero-cost, privacy-preserving, and fast extraction/appraisal.
*   **Tech Stack**: Scikit-Learn, SpaCy, or quantized local LLMs (e.g., Llama-3-3B-Instruct).
*   **Process**:
    1.  Train a local NER (Named Entity Recognition) model or sequence-to-sequence model on accumulated data to replace Gemini for data extraction.
    2.  Train a regression model (e.g., XGBoost, Random Forest) to predict market prices and economic yield based on historical attributes.
*   **Result**: Elimination of external API dependencies, complete data sovereignty, and zero operational API costs.
