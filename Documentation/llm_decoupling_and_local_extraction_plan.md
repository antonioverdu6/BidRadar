# Desacoplamiento de LLM y Extracción Local a 0 Coste

> [!IMPORTANT]
> **Documento Vivo (Living Document)**: Este documento define la arquitectura estratégica para desacoplar el pipeline de las cuotas de API de Gemini e integrar modelos locales y heurísticos de 0 tokens. **Se irá modificando y actualizando dinámicamente** conforme avance la implementación y cambien los requisitos.

---

## 1. Visión y Objetivo Estratégico

El objetivo primario para la **sesión de la tarde (Tarea Prioritaria #1)** es eliminar la dependencia exclusiva de la API de Gemini, evitando el consumo masivo de tokens en cada scraping diario de subastas.

Se diseñará una arquitectura multi-proveedor desacoplada mediante un patrón **Factory**, permitiendo alternar entre:
1. **Modelos Locales Ilimitados**: Ollama, vLLM, LM Studio (ej. `Qwen 2.5`, `Llama 3.2`, `Phi-4`) ejecutados en hardware local a **0 coste de tokens**.
2. **APIs Gratuitas de Alto Volumen**: Groq API (14.4k peticiones/día), DeepSeek API, o HuggingFace Inference.
3. **Parseo Heurístico Determínico (0 Tokens)**: Motor regex puro sin llamadas LLM para lotes sencillos o estandarizados.
4. **Gemini 2.5 Flash**: Mantenido únicamente como proveedor de respaldo de último nivel (*last-resort fallback*).

---

## 2. Arquitectura de Componentes

```
┌────────────────────────────────────────────────────────┐
│             Pipeline Principal (main.py)               │
└──────────────────────────┬─────────────────────────────┘
                           │
                           ▼
┌────────────────────────────────────────────────────────┐
│     Factory de Extractores (ExtractorFactory)           │
│  (Configurado por env: `EXTRACTOR_PROVIDER=ollama`)   │
└──────┬───────────────────┬───────────────────┬─────────┘
       │                   │                   │
       ▼                   ▼                   ▼
┌──────────────┐    ┌──────────────┐    ┌──────────────┐
│ Ollama/vLLM  │    │  Heuristic   │    │    Gemini    │
│  Extractor   │    │  Extractor   │    │  Extractor   │
│ (Local/Free) │    │  (0 Tokens)  │    │  (Fallback)  │
└──────────────┘    └──────────────┘    └──────────────┘
```

---

## 3. Estrategia de Implementación (Sesión de la Tarde)

### Fase 1: `ExtractorFactory` & Interfaz Unificada
- Ampliar [`BaseExtractor`](file:///C:/Users/antov/Developer/AuctionsScrapping/src/processing/base_extractor.py#L5) para soportar extracción de ítems y análisis cuantitativo de PDFs.
- Crear `ExtractorFactory` en `src/processing/extractor_factory.py` para instanciar dinámicamente el extractor según `EXTRACTOR_PROVIDER` (`ollama`, `local_openai`, `groq`, `heuristic`, `gemini`).

### Fase 2: Extractores Locales Ilimitados
- **`OllamaExtractor`**: Cliente HTTP ligero (`httpx`) hacia `http://localhost:11434/v1` con Structured Outputs en JSON Schema.
- **`HeuristicExtractor`**: Motor local basado en expresiones regulares para extraer cantidad, marca, modelo y categoría sin invocar ningún LLM.

### Fase 3: Cadena de Respaldo Híbrida (`FallbackChainExtractor`)
- Cadena jerárquica: Intentar `Ollama Local` ➔ Intentar `Groq API` ➔ Fallback a `Regex Heurístico` ➔ Fallback a `Gemini`.

---

## 4. Estado de Tareas para la Tarde

- [ ] **Tarea 1**: Crear `src/processing/extractor_factory.py` y configuración `EXTRACTOR_PROVIDER`.
- [ ] **Tarea 2**: Implementar `OllamaExtractor` (`src/processing/local_extractor.py`).
- [ ] **Tarea 3**: Implementar `HeuristicExtractor` (`src/processing/heuristic_extractor.py`).
- [ ] **Tarea 4**: Integrar `FallbackChainExtractor` en [`main.py`](file:///C:/Users/antov/Developer/AuctionsScrapping/main.py#L37).
- [ ] **Tarea 5**: Actualizar suite de tests en `tests/test_extractor_factory.py`.
