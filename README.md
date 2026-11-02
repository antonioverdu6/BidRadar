# 📡 BidRadar — Multi-Portal Auction Intelligence & Opportunity Tracker (`v3.35.4`)

**BidRadar** es un pipeline de datos de nivel de producción optimizado para la ingesta automatizada en 2 fases (Staging Batch ETL), extracción semántica estructurada con SLMs locales (Ollama Qwen 2.5 7B con ciclo de vida VRAM automatizado), filtrado heurístico avanzado contra anomalías y prints de arte, evaluación probabilística de margen financiero y despacho de alertas individualizadas por producto a Telegram con fichas ejecutivas en Telegraph Instant View.

---

## 🚀 Portales Integrados (9 Portales)

- 🏛️ **BOE (Judicial / Administración Pública)**
- 📦 **Escrapalia (Bienes Muebles & Concursales)**
- 🏢 **e-Activos (Subastas Concursales & Judiciales)**
- ⚙️ **Gobid (Industrial & Liquidaciones)**
- 🛡️ **Seguridad Social TGSS (Embargos e Inmuebles/Muebles)**
- 🌍 **Troostwijk Auctions (Europa)**
- 💼 **Activos Concursales**
- 🏛️ **Agencia Tributaria AEAT**
- ⚖️ **PNSD (Delegación del Gobierno para el Plan Nacional sobre Drogas)**

---

## ⚡ Arquitectura y Características Clave

1. **Arquitectura Staging Batch ETL (Fase 1 Ingesta $\rightarrow$ Fase 2 IA Batch)**: Ingesta bruta desacoplada a disco y base de datos SQLite sin consumo de tokens en la descarga, eliminando cuellos de botella de red y bloqueos WAF.
2. **Motor de Parseo HTML5 Lexbor Estandarizado (`src/ingestion/connectors/`)**: Todos los conectores operan bajo el motor `selectolax.lexbor.LexborHTMLParser`, erradicando librerías obsoletas (Modest backend) y asegurando máxima velocidad de extracción DOM y compatibilidad estricta con pipelines CI/CD.
3. **Ingesta de Alta Fidelidad TGSS y Enlaces Directos (`src/ingestion/connectors/tgss.py`, `src/alerts/`)**: Extracción de tablas nativas HTML (tasación oficial, tipo de enajenación, cargas, fecha de subasta). Entrega de URLs directas a producto en Telegram con botón de respaldo "🏛️ Activar Sesión (Bienes Embargados)" para inicializar sesiones de navegador frías sin error.
4. **Cadena de Extracción 100% Local & Ciclo de Vida VRAM (`src/extractors/`)**:
   - **Ollama Local SLM** (`qwen2.5:7b` ejecutado localmente a 0 coste de API con privacidad completa).
   - **Gestor de Ciclo de Vida de VRAM (`src/utils/ollama_lifecycle.py`)**: Despliegue en segundo plano de `ollama serve` y desalojo instantáneo de memoria GPU (`keep_alive: 0`) al terminar el lote.
   - **Segmentador Heurístico Multi-Ítem** (RegEx determinista de alta velocidad a 0 tokens).
5. **Motor Financiero, Logística Geofenced & Filtros Anti-Anomalías (`src/valuation/`, `src/alerts/alert_filter.py`)**:
   - Fórmula legal determinista: $ENP = EMV - (EBP + ETC + ELC)$.
   - Escudo contra anomalías de tasación ($ROI > 2.000\%$ o beneficios desproporcionados) y exclusión estricta de láminas/prints decorativos, pop art y participaciones societarias.
   - Ajuste dinámico de costes de transporte según la provincia del usuario (`config.USER_LOCATION`).
6. **Alertas Individualizadas por Producto (`src/alerts/`)**: Despacho de notificaciones separadas en Telegram por cada artículo individual (`ItemDetails`), cálculo de precio estimado de reventa en mercado secundario y dosieres interactivos en Telegraph Instant View.
7. **Persistencia Relacional SQLite (`src/storage/`)**: Base de datos SQLite en modo WAL (`storage/auctions_tracker.db`) con transacciones seguras, deduplicación e historial estructurado.

---

## 📂 Estructura de Dominio del Proyecto (`src/`)

```text
src/
├── core/         # Modelos Pydantic v2 (Auction, ItemDetails) y Configuración Global
├── ingestion/    # Ingesta principal, cliente BOE y conectores secundarios (Lexbor)
│   └── connectors/ # Conectores aislados (Escrapalia, TGSS, Gobid, Troostwijk, AEAT, etc.)
├── extractors/   # Motores de Extracción NLP/SLM (Ollama Local, Heurístico, Fallback Chain)
├── valuation/    # Tasación Financiera, Precios de Mercado Secundario y Guardarraíles de Margen
├── storage/      # Base de datos relacional SQLite (WAL mode) y persistencia JSON
├── alerts/       # Motor de alertas Telegram por producto, filtros de negocio y Telegraph
└── utils/        # Pool HTTP compartido, ciclo de vida Ollama y funciones auxiliares
```

---

## 🛠️ Tecnologías

- **Python 3.14** (Tipado estricto, asignación estructural de patrones, PEP 8)
- **Ingesta**: `httpx`, `selectolax` (Lexbor Engine HTML5), `pypdf`
- **Modelos & Validación**: Pydantic v2
- **Motores IA**: Ollama Local SLM (`qwen2.5:7b`), Google GenAI SDK
- **Almacenamiento**: SQLite3 (WAL Mode) + Respaldo JSON en disco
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

# 4. Ejecutar validación de imports y suite de pruebas
python -c "import pkgutil, importlib, src; [importlib.import_module(name) for _, name, _ in pkgutil.walk_packages(src.__path__, src.__name__ + '.')]; print('Imports OK')"
pytest

# 5. Ejecutar pipeline de escaneo
python main.py
```

---

## 📄 Licencia

Propiedad Privada — Reservados todos los derechos.
