# Plan de Expansión Multi-Portal: BOE Auction Tracker

## 1. Visión General
Ampliar la cobertura del crawler desde las subastas judiciales públicas (BOE) y liquidaciones B2B básicas (Escrapalia) hacia una red nacional e internacional de portales de subastas, concursos de acreedores y enajenaciones de bienes muebles de alta rotación (electrónica, maquinaria, mobiliario de oficina, stock comercial).

---

## 2. Mapa de Portales por Ámbito y Categoría

### A. Ámbito Nacional (España)

#### 1. Organismos Públicos y Estatales
| Portal | Tipo de Enajenación | Bienes Target | Complejidad Técnica | Prioridad |
| :--- | :--- | :--- | :--- | :--- |
| **BOE Subastas** | Judicial / Notarial / AEAT | Informática, Mobiliario, Maquinaria, Stock | `httpx` + `selectolax` (Implementado) | **Alta (Base)** |
| **Seguridad Social (TGSS)** | Embargos TGSS | Vehículos industriales, Maquinaria, Lotes | `httpx` + HTML Parsing | **Alta** |
| **AEAT Directo** | Adjudicación Directa | Stock comercial, electrónica, mercancías | Scraping HTML / Formularios | **Media** |
| **PNSD (Delegación del Gobierno)** | Bienes Incautados (Drogas) | Electrónica de alta gama, Maquinaria, Vehículos | HTML / PDF Catalogs | **Media** |
| **Subastas Notariales (ANCERT)** | Notarial / Vía mercantil | Bienes muebles corporativos | HTML Parsing | **Baja** |

#### 2. Entidades Especializadas y Concursales (B2B / Concurso de Acreedores)
| Portal | Tipo de Enajenación | Bienes Target | Complejidad Técnica | Prioridad |
| :--- | :--- | :--- | :--- | :--- |
| **Escrapalia / Surus** | Liquidación Industrial / Concursal | Maquinaria, Equipamiento IT, Stock | API REST (`https://api.escrapalia.com`) | **Alta (Parcial)** |
| **e-Activos (e-subastas.es)** | Concursal / Entidad Especializada | Maquinaria industrial, IT, Stock, Mobiliario | HTML + Ajax API | **Alta** |
| **Activos Concursales** | Concursos de Acreedores | Maquinaria, Mobiliario oficina, Vehículos | HTML Parsing | **Alta** |
| **Gobid España (gobid.es)** | Concursal e Industrial | Equipos industriales, IT, Mobiliario | API REST / JSON hidden endpoints | **Alta** |
| **Tradrap / E-Trapp** | Realización Concursal | Equipos, Stock, Vehículos | HTML Scraping | **Media** |
| **Surus Inversa / Vendo.es** | Excedentes Corporativos | Equipamiento de oficina, Informática | Scraping HTML | **Media** |

---

### B. Ámbito Internacional (Unión Europa & Global)

#### 1. Europa (UE)
| Portal | Cobertura | Bienes Target | Notas Técnicas | Prioridad |
| :--- | :--- | :--- | :--- | :--- |
| **Troostwijk Auctions** | Paneuropeo (NL, DE, ES, FR) | Maquinaria, Herramientas, IT, Stock | Backend JSON API (Gran volumen) | **Alta** |
| **Surplex** | Paneuropeo (DE, ES, IT, PL) | Maquinaria industrial y de metal/madera | Web API / HTML Parsing | **Alta** |
| **NetBid Auctions** | Alemania / Europa Central | Equipos comerciales e industriales | HTML Parsing | **Media** |
| **Agorastore** | Francia | Sector público y corporativo francés | HTML Scraping | **Baja** |
| **Industrial Auctions** | Europa | Maquinaria alimentaria y embalaje | HTML Parsing | **Baja** |

#### 2. EE.UU. & Global
| Portal | Cobertura | Bienes Target | Notas Técnicas | Prioridad |
| :--- | :--- | :--- | :--- | :--- |
| **Liquidation.com (Liquidity Services)** | Global / EE.UU. | Devoluciones Amazon/Target, Electrónica, Stock | REST API / Scraping | **Fase V3** |
| **GovDeals** | EE.UU. / Canadá | Excedentes gubernamentales | HTML / GraphQL | **Fase V3** |
| **Ritchie Bros. / IronPlanet** | Global | Maquinaria pesada y transporte | API REST | **Fase V3** |

---

## 3. Arquitectura Técnica de Expansión (Adapter Pattern)

```
                       ┌──────────────────────────────┐
                       │    BaseAuctionClient (ABC)   │
                       └──────────────┬───────────────┘
                                      │
        ┌─────────────────────────────┼─────────────────────────────┐
        ▼                             ▼                             ▼
┌──────────────┐              ┌──────────────┐              ┌──────────────┐
│  BoeClient   │              │EscrapaliaCl. │              │EActivosClient│
└───────┬──────┘              └──────┬───────┘              └──────┬───────┘
        │                            │                             │
        └────────────────────────────┼─────────────────────────────┘
                                     ▼
                      ┌──────────────────────────────┐
                      │    RawAuction Normalizer     │
                      └──────────────┬───────────────┘
                                     ▼
                      ┌──────────────────────────────┐
                      │   Gemini Multi-Portal Extr.  │
                      └──────────────┬───────────────┘
                                     ▼
                      ┌──────────────────────────────┐
                      │ Appraiser & Telegram Alert   │
                      └──────────────────────────────┘
```

### Contrato de Ingesta Unificado (`RawAuction`)
```python
class RawAuction(BaseModel):
    portal_id: str             # p.ej. "boe", "escrapalia", "eactivos"
    source_auction_id: str     # ID nativo del portal
    url: str                   # Enlace directo
    title: str                 # Título original
    description: str           # Texto desestructurado/html limpio
    category_hint: str         # Categoría sugerida por el portal
    end_date: datetime         # Fecha límite de pujas
    starting_bid: float        # Valor inicial o puja actual
    location: str              # Provincia / País
    raw_payload: dict          # Datos crudos para trazabilidad
```

---

## 4. Hoja de Ruta e Implementación por Fases

### Fase 1: Consolidación Nacional (España)
1. Abstract class `BaseAuctionClient` en `src/ingestion/base_client.py`.
2. Conector **e-Activos (`EActivosClient`)**.
3. Conector **Gobid España (`GobidClient`)**.
4. Conector **Seguridad Social / TGSS (`TgssClient`)**.

### Fase 2: Expansión Paneuropea (UE)
1. Conector **Troostwijk Auctions (`TroostwijkClient`)** (API backend).
2. Conector **Surplex (`SurplexClient`)**.
3. Soporte multi-divisa (EUR, GBP) y cálculo de logística transfronteriza en `Appraiser`.

### Fase 3: Expansión Global (EE.UU. & Liquidadoras de Recommerce)
1. Conector **Liquidation.com** para lotes masivos de Amazon/Target.
2. Adaptación de aranceles e importación en el motor de valoración.
