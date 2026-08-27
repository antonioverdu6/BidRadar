# Contexto del Proyecto: BOE Auction Tracker
Pipeline de datos de nivel de producción optimizado para la ingesta, filtrado heurístico, evaluación probabilística con GenAI y alerta automatizada de subastas de bienes muebles de alta rotación (electrónica, textil, mobiliario de oficina).

## Stack Técnico Obligatorio
- Python 3.14 (Tipado estricto, asignación estructural de patrones, generics modernos).
- Ingesta & Extracción: `httpx` y `selectolax` (Lexbor engine) para parseo HTML/XML de alta velocidad.
- Contratos de Datos: `pydantic` (v2) para validación de esquemas e inyección de datos.
- GenAI: SDK oficial `google-genai` utilizando Structured Outputs (`response_schema`).

## Protocolo Obligatorio de Inicio de Sesión
0. **Inspección de Documentación**: Lo PRIMERO que debe hacer cualquier agente o subagente al comenzar una sesión es leer y revisar la documentación en `Documentation/` (`project_overview_and_direction.md`, `pending_tasks.md`, `architecture_pillars.md`, `valuation_strategy.md`) para alinearse con la dirección estratégica, estado actual y arquitectura antes de realizar cambios.

## Estilo y Estándares de Código
1. **Naming Convention**: Todo el código debe usar `snake_case` estrictamente para variables, funciones, métodos y propiedades de clases (siguiendo la convención estándar PEP 8). Las clases usarán `PascalCase`.
2. **Language**: Todo el código fuente (nombres de variables, logs, comentarios, docstrings y excepciones) debe escribirse exclusivamente en **inglés**.
3. **Menos es Más**: Código minimalista, modular y auto-explicativo. Evita dependencias de infraestructura pesada; usa almacenamiento local basado en archivos JSON estructurados.
4. **Idempotencia y Resiliencia**: El código debe diseñarse para ejecuciones diarias automatizadas. Debe incluir lógica para verificar si un ID de subasta ya ha sido procesado localmente antes de re-evaluarlo y manejar excepciones explícitas de red (`HTTPError`) y parseo.


## Entregables de Documentación Obligatorios (Por interacción)
- **CHANGELOG.md**: Si la generación introduce cambios funcionales, la respuesta debe incluir un snippet formateado en Markdown listo para añadir al archivo de registro de cambios, detallando la versión conceptual del módulo y los cambios realizados.
- **Architecture Pillars**: Cada vez que se diseñe un componente central (Ingesta, Filtrado, GenAI, Alertas), se debe generar un bloque de documentación `.md` conciso que explique la estrategia de diseño elegida, los selectores/endpoints clave y la mitigación de fallos de ese pilar.

## Reglas de Interacción (Brevidad Extrema)
- Proporciona código limpio listo para producción con type hints.
- Cero explicaciones teóricas, introducciones o saludos.
- Maximiza la densidad de información por token.