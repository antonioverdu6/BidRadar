# 📡 BidRadar — Multi-Portal Auction Intelligence & Opportunity Tracker (`v3.21.0`)

**BidRadar** es un pipeline de datos de alto rendimiento optimizado para la ingesta automatizada en 2 fases (Staging Batch ETL), extracción semántica probabilística con IA (Groq Cloud 70B, Modal Dedicated SLM, Gemini 2.0 Flash) y alerta en tiempo real de subastas públicas de bienes muebles (electrónica, informática, herramientas, maquinaria, stock comercial).

---

## 🚀 Portales Integrados (9 Portales)

- 🏛️ **BOE (Judicial / Administración Pública)**
- 📦 **Escrapalia (Bienes Muebles & Concursales)**
- 🏢 **e-Activos (Subastas Concursales & Judiciales)**
- ⚙️ **Gobid (Industrial & Liquidaciones)**
- 🛡️ **Seguridad Social TGSS (Embargos)**
- 🌍 **Troostwijk Auctions (Europa)**
- 💼 **Activos Concursales**
- 🏛️ **Agencia Tributaria AEAT**
- ⚖️ **PNSD (Delegación del Gobierno)**

---

## ⚡ Arquitectura y Características Clave

1. **Arquitectura Staging Batch ETL (Fase 1 Ingesta $\rightarrow$ Fase 2 IA Batch)**: Ingesta bruta desacoplada a disco/SQLite sin coste de IA en la descarga, eliminando límites de API y bloqueos de red.
2. **Cadena de Extracción Multi-Proveedor (`src/extractors/`)**:
   - **Groq Cloud API** (`qwen/qwen3.6-27b` a ~500 tokens/seg, coste 0,00 €).
   - **Servidor Dedicado Modal** (`Qwen 2.5 7B` en GPU Nvidia T4 con escalado a cero).
   - **Google Gemini Cloud** (`gemini-2.0-flash`).
   - **Heurístico Multi-Ítem** (Segmentador RegEx a 0 tokens).
3. **Motor Financiero & Precios de Mercado (`src/valuation/`)**: Tasación determinista ($EBP$, $ENP$, $ROI$) y precios de mercado secundario (Wallapop, eBay, Milanuncios, AutoScout24).
4. **Persistencia Relacional SQLite (`src/storage/`)**: Base de datos SQLite en modo WAL con cola de staging e índices de alto rendimiento.
5. **Alertas en Tiempo Real (`src/alerts/`)**: Notificaciones Push en Telegram con vista previa en Telegraph Instant View.

---

## 📂 Estructura de Dominio del Proyecto (`src/`)

```text
src/
├── core/         # Modelos Pydantic v2 (Auction, ItemDetails) y Configuración
├── ingestion/    # Ingesta principal y cliente BOE
│   └── connectors/ # Conectores aislados por portal (Escrapalia, TGSS, Gobid, etc.)
├── extractors/   # Motores de Extracción NLP/LLM (Groq, Modal/Ollama, Gemini, Heurístico)
├── valuation/    # Algoritmos de Tasación Financiera y Precios de Mercado
├── storage/      # Base de datos SQLite y Persistencia
├── alerts/       # Motor de alertas Telegram y Telegraph Instant View
└── utils/        # Pool HTTP compartido y funciones auxiliares
```

---

## 🛠️ Tecnologías

- **Python 3.14** (Tipado estricto, asignación de patrones)
- **Ingesta**: `httpx`, `selectolax` (Lexbor Engine), `pypdf`
- **Motores IA**: Groq Cloud API, Modal Labs (GPU T4), Google GenAI SDK
- **Almacenamiento**: SQLite3 + Pydantic v2
- **Alertas**: Telegram Bot API + Telegraph API

---

## 📦 Instalación y Ejecución

```bash
# 1. Clonar el repositorio
git clone https://github.com/antonioverdu6/BidRadar.git
cd BidRadar

# 2. Instalar dependencias
pip install -r requirements.txt

# 3. Configurar variables de entorno (.env)
cp .env.example .env

# 4. Ejecutar suite de pruebas
python -m pytest

# 5. Ejecutar pipeline de escaneo
python main.py
```

---

## 📄 Licencia

Propiedad Privada — Reservados todos los derechos.
