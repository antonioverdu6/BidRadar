# 📡 BidRadar — Multi-Portal Auction Intelligence & Opportunity Tracker

**BidRadar** es un pipeline de datos inteligente de alta velocidad para la ingesta automatizada, filtrado heurístico, tasación probabilística con IA (Google Gemini API) y alerta en tiempo real de subastas de bienes muebles (electrónica, herramientas, maquinaria, stock comercial).

---

## 🚀 Portales Integrados

- 🏛️ **BOE (Judicial / Administración Pública)**
- 📦 **Escrapalia (Bienes Muebles & Concursales)**
- 🏢 **e-Activos (Subastas Concursales & Judiciales)**
- ⚙️ **Gobid (Industrial & Liquidaciones)**

---

## ⚡ Características Principales

1. **Estrategia Híbrida de Valoración (0 Tokens)**: Pre-filtrado determinista que descarta subastas sin margen antes de consultar la API.
2. **Caché Local de Precios (`PriceCache`)**: Base de datos de precios de mercado secundario (Wallapop, Milanuncios, eBay) para evitar consultas repetidas.
3. **Persistencia Relacional (`DatabaseStorage`)**: Histórico en SQLite con modo WAL e índices de alto rendimiento.
4. **Alertas en Tiempo Real**: Notificaciones dinámicas en Telegram con vista previa corta y desplegable completo en Telegraph Instant View.

---

## 🛠️ Tecnologías

- **Python 3.14** (Tipado estricto, asignación de patrones)
- **Ingesta**: `httpx`, `selectolax` (Lexbor Engine)
- **IA**: SDK oficial `google-genai` (Structured Outputs)
- **Almacenamiento**: SQLite3 + Pydantic v2
- **Alertas**: Telegram Bot API + Telegraph API

---

## 📦 Instalación

```bash
# 1. Clonar el repositorio
git clone https://github.com/TU-USUARIO/BidRadar.git
cd BidRadar

# 2. Instalar dependencias
pip install -r requirements.txt

# 3. Configurar variables de entorno (.env)
cp .env.example .env
```

---

## 🏃 Ejecución de Pruebas

```bash
python -m pytest
```

---

## 📄 Licencia

Propiedad Privada — Reservados todos los derechos.
