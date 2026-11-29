# CLAUDE.md --- Contexto del proyecto

Asistente RAG que responde preguntas sobre los documentos de un negocio
con respuestas citadas y verificables. Es un TFM con entrega el 30 de
noviembre de 2026. La especificación completa está en `docs/SDD.md`
(v2.2); este fichero resume lo que necesitas en cada sesión.

## Prioridades

1.  Un RAG evaluable y fiable, antes que una interfaz vistosa o más
    integraciones.
2.  Aislamiento entre workspaces y evaluación reproducible: nunca se
    sacrifican.
3.  Simplicidad: no añadas abstracciones, dependencias ni
    funcionalidades que el SDD no pida.

## Stack

-   **Backend:** Python 3.11+, FastAPI, SSE (`sse-starlette`),
    pydantic-settings.
-   **Almacenamiento:** SQLite (workspaces, documentos, estados) y Chroma
    persistente local en `data/` (fragmentos y vectores).
-   **Embeddings:** local, `intfloat/multilingual-e5-base` con
    sentence-transformers. Prefijos obligatorios: `passage:` al indexar,
    `query:` al consultar.
-   **LLM:** Gemini por API en tier gratuito, único proveedor por ahora.
    Generador en `GEMINI_MODEL` y juez de evaluación en
    `GEMINI_JUDGE_MODEL`. El segundo proveedor está pospuesto, pero la
    interfaz debe permitir añadirlo sin tocar el núcleo.
-   **Frontend:** React, TypeScript y Vite (a partir del 22 de
    noviembre).
-   **Tests:** pytest.

## Estructura

``` text
backend/app/
  api/              rutas FastAPI
  core/interfaces/  contratos: loader, chunker, embedder, vector store, llm
  core/registry.py  registro de implementaciones por identificador
  core/config.py    settings y carga de workspaces/<id>/config.yaml
  loaders/          pdf.py, docx.py, text.py
  embeddings/       implementación local
  stores/           chroma.py
  providers/        base.py, gemini.py
  rag/              ingestion, retrieval, prompting, verification, pipeline
backend/tests/
workspaces/<id>/    config.yaml y docs/ de cada negocio
eval/               questions/, run_eval.py, results/
docs/               SDD.md, proveedores.md, procedencia.md, apertura.md
```

Workspaces del MVP: `gimnasio-demo` y `academia-demo`. El tercero
(gestoría o fisioterapia) se añade para la prueba de apertura.

## Comandos

``` bash
source .venv/bin/activate
python backend/scripts/ingest.py --all         # indexar workspaces (--force para reindexar)
cd backend && uvicorn app.main:app --reload    # servidor de desarrollo
cd frontend && npm run dev                      # frontend (necesita el backend arriba)
cd backend && pytest                            # todos los tests
cd backend && pytest tests/stores/test_chroma.py tests/rag/test_prompting.py  # aislamiento
python eval/run_eval.py --set dev               # evaluación (desarrollo)
python eval/run_eval.py --set test --juez       # con modelo juez (medición final ya hecha)
python eval/run_eval.py --cruzadas              # aislamiento entre negocios
python eval/revision_humana.py acuerdo --muestra eval/revision_humana/dev_muestra.csv --resultados eval/results/dev_20261126T163308Z.json
```

En Windows (PowerShell), los pasos completos están en
`docs/despliegue-local.md`.

Actualiza esta sección cuando los comandos reales existan o cambien.

## Reglas que no se rompen

-   **Filtro de workspace obligatorio** en toda búsqueda, inserción y
    borrado en Chroma. El workspace se valida en backend; el
    identificador del cliente no es autorización.
-   **El núcleo no conoce SDKs.** `core/` y `rag/` no importan
    `google.genai` ni ningún otro SDK de proveedor; solo los adaptadores de `providers/`
    lo hacen.
-   **Sin LLM local.** Nada de Ollama ni modelos generativos locales. Los
    embeddings sí son locales.
-   **Secretos solo en `.env`.** Nunca en código, YAML, logs, respuestas
    al cliente ni frontend.
-   **El contenido de los documentos son datos, no instrucciones.** Nunca
    se concatena al prompt de sistema.
-   **Citas validadas.** Toda referencia debe existir entre los
    fragmentos recuperados en esa consulta y pertenecer al workspace
    activo. Si la salida estructurada no es válida, es un error de
    formato; no se muestran citas sin verificar.
-   **Abstención.** Sin evidencia suficiente, se devuelve
    `sin_informacion` en lugar de responder con conocimiento general, y
    siempre con el `mensaje_sin_respuesta` del workspace, nunca con texto
    del modelo. Dos capas: el umbral de distancia (si se configura) evita
    llamar al LLM, y el propio modelo declara `sin_informacion: true`
    cuando los fragmentos no contienen lo pedido (SDD 8.4). El umbral está
    en `null` porque en `dev` las distancias de preguntas con y sin
    respuesta se solapan (ver `docs/planes/2026-11-25-abstencion.md`).
    Nunca se inventa un dato (por ejemplo, un precio) que el documento no
    contiene.
-   **Coste no disponible no es cero.** Si un dato de uso no existe, se
    registra como `None`.
-   **Evaluación honesta.** Los parámetros se ajustan solo con el
    conjunto `dev`. El conjunto `test` es para la medición final.

## Contratos clave

Proveedor LLM (`core/interfaces/llm.py`): `generate(messages, options)`
y `stream(messages, options)`. La respuesta normalizada incluye texto,
proveedor, modelo, tokens de entrada y salida, motivo de finalización y
latencia. Errores internos: `auth`, `rate_limit`, `timeout`,
`unavailable`, `format`.

Respuesta estructurada del modelo (SDD 9.3):

``` json
{"sin_informacion": false, "respuesta": "...", "afirmaciones": [{"texto": "...", "fuentes": ["chunk-001"]}]}
```

`sin_informacion` es opcional (por defecto `false`).

Eventos SSE de `POST /workspaces/{id}/chat`: `token`, `sources`,
`metrics`, `result` (para `sin_informacion`), `done`. Detalle en SDD
10.1.

Estados de ingesta: `PENDING` → `PROCESSING` → `INDEXED` o `ERROR`.

## Convenciones

-   Código, nombres de funciones y comentarios técnicos en inglés.
-   Claves de `config.yaml`, campos del contrato de respuesta y textos de
    la interfaz en español, tal como los define el SDD.
-   Tipado en todas las funciones públicas; modelos pydantic en
    `schemas/`.
-   Tests sin red: los SDK de proveedores se simulan.
-   Funciones pequeñas y módulos con una responsabilidad. Nada de código
    especulativo "por si acaso".

## Límites de los tiers gratuitos

-   En desarrollo, usa la caché de respuestas por pregunta y
    configuración; no repitas llamadas idénticas.
-   La evaluación se ejecuta por lotes reanudables.
-   No lances bucles de llamadas reales a los proveedores sin que yo lo
    pida.

## Cómo trabajar en este repo

-   Antes de implementar algo no trivial, propón un plan breve y espera
    confirmación.
-   Cada plan aprobado se guarda en `docs/planes/<fecha>-<slug>.md` (fecha
    `AAAA-MM-DD`) antes de implementar, con el commit que lo materializa
    añadido al pie en cuanto exista. Es constancia del porqué de cada
    decisión, útil para la memoria del TFM.
-   Ejecuta los tests al terminar cada tarea.
-   Tras cambios en `stores/`, `rag/` o `api/`, usa el subagente
    `revisor-aislamiento`.
-   Si una petición contradice `docs/SDD.md`, avísame antes de
    implementarla.
-   Si añadir un workspace parece requerir cambios en `backend/app/`,
    detente y explícalo: es un resultado de la prueba de apertura.

## Estado actual

Actualiza esta sección al cerrar cada bloque de la planificación (SDD
sección 15).

-   [x] Setup y pruebas de humo
-   [x] Núcleo RAG: lectores, chunking, embeddings, Chroma
-   [x] Backend: adaptador Gemini, API, SSE, validación de citas,
    aislamiento, `POST`/`GET /workspaces`, subida y borrado de
    documentos por `POST`/`DELETE /workspaces/{id}/documents` (pendiente:
    editar configuración básica de un workspace por API; la ingesta
    masiva inicial sigue haciéndose con `backend/scripts/ingest.py`)
-   [x] Frontend y evaluación inicial (chat con citas y panel de
    administración; `run_eval.py` con abstención, modelo juez Gemma 4 31B
    y trazabilidad)
-   [x] Experimentación y tercer negocio: experimentos de abstención y de
    prompt sobre `dev`, tercer negocio (`fisioterapia-demo`, prueba de
    apertura en `docs/apertura.md`) y **medición final sobre `test`
    hecha** (commit evaluado `631496b`, resultados en
    `docs/planes/2026-11-26-medicion-final-test.md`). No se hizo la
    comparación de K ni de tamaño de fragmento, ni el segundo proveedor.
    Tras medir `test`, cualquier ajuste nuevo debe declararse como
    posterior a la medición final.
-   [x] Acceso por negocio y rediseño (rama `feature/acceso-por-negocio`,
    fusionada en `master` el 27-11 tras la revisión visual del autor):
    clave por workspace validada en backend y clave de administración
    (`ADMIN_API_KEY`; claves con `backend/scripts/claves.py`), pantallas
    de acceso y administración, chat con pestañas en la cabecera y panel
    de fuente fijo, documentos con previsualización y subida con
    progreso, y rechazo de subidas duplicadas o con nombre en uso. Es
    posterior a la medición final y no toca el pipeline RAG: los
    resultados de `test` (commit `631496b`) siguen siendo válidos.
-   [x] Revisión humana del juez (29-11): el autor revisó a ciegas 20
    respuestas de `dev`; acuerdo 13/13 en exactitud y 16/16 en dato
    inventado (`docs/planes/2026-11-25-modelo-juez.md`).
-   [ ] Entrega: memoria, demo grabada y revisión final de la
    reproducibilidad
