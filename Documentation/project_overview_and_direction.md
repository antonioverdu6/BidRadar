# Contexto Global y Dirección del Proyecto: BOE Auction Tracker

## 1. Visión y Objetivo Estratégico
El **BOE Auction Tracker** es una plataforma automatizada de alto rendimiento en Python orientada al **arbitraje e inversión en subastas públicas judiciales de bienes muebles** del Boletín Oficial del Estado (BOE) y 8 portales concurrentes en España y Europa. 

El sistema elimina el trabajo manual de revisar cientos de edictos judiciales desestructurados, identificando en tiempo real oportunidades de alta rentabilidad (**ROI > 50%**) en bienes tangibles de alta rotación (mobiliario de oficina, equipos informáticos, electrónica, maquinaria industrial, instalaciones y stock comercial).

---

## 2. Arquitectura Staging Batch ETL (Flujo de Datos en 2 Fases)

```
┌────────────────────────────────────────────────────────────────────────┐
│ FASE 1: Ingesta Bruta & Almacenamiento Local (0 Coste IA / 0 Rate Limits)│
│                                                                        │
│ Ingesta Multi-Portal (9 Portales)                                      │
│  ├── BOE Judicial (mTLS + Cookies)                                      │
│  ├── Escrapalia B2B (OAuth Token)                                      │
│  └── Conectores (e-Activos, Gobid, TGSS, Troostwijk, AEAT, PNSD, etc.) │
│                                                                        │
│ Descarga Completa de Metadatos + Fichas + PDFs (PdfParser)             │
│                                                                        │
│ Guardado en Disco Local / SQLite Staging (`staged_auctions`)           │
└───────────────────────────────────┬────────────────────────────────────┘
                                    │
                                    ▼
┌────────────────────────────────────────────────────────────────────────┐
│ FASE 2: Extracción Semántica & Tasación Financiera Batch Offline        │
│                                                                        │
│ Cadena de Extracción Multi-Proveedor (`src/extractors/factory.py`)     │
│  ├── 1. Groq Cloud API (Qwen 3.6 27B / 0,00€)                          │
│  ├── 2. Servidor Dedicado Modal (Ollama Qwen 2.5 7B en GPU T4)        │
│  ├── 3. Google Gemini Cloud API (Gemini 2.0 Flash)                     │
│  └── 4. Heurístico Multi-Ítem (0 Tokens / RegEx)                       │
│                                                                        │
│ Motor de Tasación Financiera (`src/valuation/appraiser.py`)            │
│ Precios de Mercado Secundario (`src/valuation/market_pricer.py`)       │
│ Almacenamiento Relacional SQLite + JSON Backup (`src/storage/`)        │
│ Alertas Push Telegram & Vista Instantánea Telegraph (`src/alerts/`)    │
└────────────────────────────────────────────────────────────────────────┘
```

---

## 3. Estructura Modular por Dominio (`src/`)

```text
src/
├── core/                   # Modelos Pydantic v2 (Auction, ItemDetails) y Configuración
├── ingestion/              # Ingesta principal, cliente BOE y parser PDF
│   └── connectors/         # Conectores aislados por portal (Escrapalia, TGSS, Gobid, etc.)
├── extractors/             # Motores de Extracción NLP/LLM (Groq, Modal/Ollama, Gemini, Heurístico)
├── valuation/              # Algoritmos de Tasación Financiera y Precios de Mercado Secundario
├── storage/                # Base de datos relacional SQLite y Persistencia en disco
├── alerts/                 # Motor de alertas Push Telegram, Bot listener e Instant View
└── utils/                  # Pool HTTP compartido y limpieza de texto
```

---

## 4. Decisiones de Diseño Clave

### A. Ingesta Desacoplada Anti-Bloqueos (Patrón Staging)
- **Fase 1 (Descarga Bruta)**: Ingesta directa sin llamadas a la IA. Guarda en disco/SQLite 100% de la información (descripciones y texto extraído de PDFs) sin filtros que puedan perder chollos.
- **Fase 2 (Extracción Batch)**: Inferencia semántica offline ejecutada a ritmo constante sobre el disco local, evitando cuellos de botella de red o cortes de peticiones.

### B. Extracción NLP Multi-Proveedor Resiliente
- **Groq Cloud API (`qwen/qwen3.6-27b`)**: Motor principal en la nube con velocidad supercomputacional (~500 tokens/seg, coste 0,00 €).
- **Servidor Dedicado en Nube (`Modal Labs`)**: Despliegue propio de `Qwen 2.5 7B` en GPU Nvidia T4 con escalado a cero (0,00 € inactivo).
- **Fallback Heurístico**: Segmentador por expresiones regulares para lotes multi-ítem a 0 tokens de coste.

### C. Motor Financiero Determinista (`Appraiser`)
- **Puja Recomendada ($EBP$)**: Base legal del 50% de la valoración de tasación judicial ($V \times 0.50$).
- **Impuestos / Tasas ($ETC$)**: 10% sobre la puja.
- **Logística Geolocalizada ($ELC$)**: Descuento del 50% en transporte para lotes locales en la provincia del usuario.
- **Clasificación**:
  - **GOLD (Tier 1)**: $ROI \ge 50\%$ y $ENP \ge 500€$.
  - **SILVER (Tier 2)**: $ROI \ge 30\%$ y $ENP \ge 200€$.
  - **TRASH (Tier 3)**: Descartadas sin alerta.
