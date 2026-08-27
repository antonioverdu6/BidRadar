# Contexto Global y Dirección del Proyecto: BOE Auction Tracker

## 1. Visión y Objetivo Estratégico
El **BOE Auction Tracker** es una plataforma automatizada en Python orientada al **arbitraje e inversión en subastas públicas judiciales de bienes muebles** del Boletín Oficial del Estado (BOE). 

El sistema elimina el trabajo manual de revisar cientos de edictos judiciales desestructurados, identificando en tiempo real oportunidades de alta rentabilidad (**ROI > 50%**) en bienes tangibles de alta rotación (mobiliario de oficina, equipos informáticos, electrónica, maquinaria industrial, instalaciones y stock comercial).

---

## 2. Arquitectura de Componentes y Flujo de Datos

```
┌────────────────────────┐
│   Ingesta BOE (POST)   │ ──► Filtrado de Subcategorías Tangibles (7, 6, 5, 2, 8)
└───────────┬────────────┘
            │
            ▼
┌────────────────────────┐
│ Validación en Vivo     │ ──► Validación de Fecha de Fin (end_date > datetime.now())
└───────────┬────────────┘     (Descarte automático de histórico 2015-2025)
            │
            ▼
┌────────────────────────┐
│  Extracción Semántica  │ ──► Normalización NLP a Pydantic (ItemDetails)
│  (GenAI LLM Extractor) │     (Marca, Modelo, Cantidad, Estado, Liquidez)
└───────────┬────────────┘
            │
            ▼
┌────────────────────────┐
│ Motor Financiero       │ ──► EBP (50% V) | ETC (10%) | ELC (Logística)
│ (`Appraiser`)          │     ENP (Beneficio Neto) | ROI (%) | Tiers (GOLD/SILVER/TRASH)
└───────────┬────────────┘
            │
            ▼
┌────────────────────────┐
│ Almacenamiento & Alert │ ──► JSON particionado (storage/auctions/YYYY/MM/ID.json)
└────────────────────────┘     Notificaciones en tiempo real (Telegram / Webhook)
```

---

## 3. Decisiones de Diseño Clave e Implementación

### A. Ingesta Eficiente y Descarte de Basura Corporativa
- **Método HTTP POST**: Envío de peticiones form-data con `accion=Buscar` a `subastas_ava.php`.
- **Filtro de Subcategorías Tangibles (`Config.TARGET_SUBCATEGORIES`)**:
  - `7`: Mobiliario (mesas, sillas, oficina).
  - `6`: Utensilios y herramientas (ordenadores, electrónica, IT).
  - `5`: Maquinaria industrial.
  - `2`: Instalaciones (climatización, aire acondicionado).
  - `8`: Mercaderías y materias primas (stock).
  - *Descarte de la Subcategoría `99` (Participaciones sociales en S.L., créditos y derechos intangibles, que representan el ~75% del volumen del BOE).*

### B. Validación de Subastas Vivas (Filtro Anti-Histórico)
- Se extrae y parsea `end_date` desde las tablas del BOE (`Fecha de conclusión`).
- Se descarta cualquier registro con `end_date < datetime.now()`, evitando procesar subastas cerradas de años anteriores.

### C. Extracción NLP Sanitizada
- Se convierten las descripciones legales desestructuradas en objetos Pydantic sanitizados (`ItemDetails`), aplicando valores por defecto para evitar errores de validación (`condition="Unknown"`, `quantity=1`, `estimated_market_value=0.0`).

### D. Motor Financiero Determinista (`Appraiser`)
- **Puja Recomendada ($EBP$)**: Base legal del 50% de la valoración de tasación judicial ($V \times 0.50$).
- **Impuestos / Tasas ($ETC$)**: 10% sobre la puja.
- **Logística ($ELC$)**: 20€ (Electrónica), 100€ (Herramientas/Stock), 350€ (Mobiliario/Maquinaria pesada).
- **Clasificación**:
  - **GOLD (Tier 1)**: $ROI \ge 50\%$ y $ENP \ge 500€$.
  - **SILVER (Tier 2)**: $ROI \ge 30\%$ y $ENP \ge 200€$.
  - **TRASH (Tier 3)**: Descartadas sin alerta.

---

## 4. Dirección Futura y Próximos Desarrollos

1. **Extractor Multi-Proveedor (Fallback GenAI)**:
   - Integración del SDK oficial `google-genai` (Gemini 2.5 Flash) como alternativa cuando la cuota de Hugging Face sea superada.
2. **Parseo de Adjuntos PDF**:
   - Descarga e inspección de edictos y valoraciones periciales adjuntas (`verCertificadoCierre`, edictos `.pdf`) mediante `pypdf`.
3. **Integración con Precios de Mercado Secundario (Fase V2)**:
   - Conexión con APIs de recommerce (eBay, Wallapop, troc) para ajustar el $EMV$ automáticamente con precios reales de mercado.
4. **Módulo de Notificaciones de Alerta**:
   - Bot de Telegram / Discord Webhook para notificar instantáneamente la aparición de cualquier subasta `GOLD` o `SILVER`.
