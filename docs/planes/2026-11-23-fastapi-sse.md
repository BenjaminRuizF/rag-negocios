# FastAPI y SSE: chat, config y documentos

- **Fecha de aprobación:** 2026-11-23
- **Commit:** (pendiente)

## Contexto

Último sub-bloque de "API y SSE". La tabla de rutas del SDD (sección 10)
tiene 8 endpoints; para no convertir esto en otro bloque gigante, lo
reduzco a los 4 que demuestran el sistema funcionando de verdad por HTTP
— el resto queda explícitamente pendiente, no descartado:

**En este bloque:**
- `GET /health`
- `GET /workspaces/{id}/config`
- `GET /workspaces/{id}/documents` (usa el SQLite ya construido)
- `POST /workspaces/{id}/chat` (SSE) — la pieza central

**Pendiente, para un bloque posterior** (CRUD de administración, no
crítico para demostrar que el RAG responde): `POST /workspaces`,
`GET /workspaces`, `POST /workspaces/{id}/documents` (subida de
ficheros), `DELETE /workspaces/{id}/documents/{doc_id}`.

### Decisiones de diseño

1. **Sin streaming real token a token del LLM.** `run_chat()` (ya
   construido) necesita el JSON completo para validar citas antes de
   enseñar nada. Aquí: `run_chat()` se ejecuta entero primero (en un
   hilo, con `asyncio.to_thread`, para no bloquear el loop de FastAPI), y
   luego la `respuesta` ya validada se trocea en varios eventos `token`
   seguidos, simulando streaming visual. Los *tipos* de evento coinciden
   exactamente con el contrato del SDD 10.1 (`token`, `sources`,
   `metrics`, `done` / `result`, `done`); lo que cambia es que no hay
   streaming real desde Gemini.
2. **`metrics` usa `latency_ms`, no `first_token_ms`** (el ejemplo del
   SDD usa una métrica que no existe sin streaming real).
3. **Errores en pleno SSE nunca incluyen `str(excepción)`.** Recogiendo
   el aviso del `revisor-aislamiento` en el bloque del pipeline: un
   evento `error` nuevo traduce cada `LLMErrorKind` a un código y mensaje
   fijos y genéricos (`auth`/`unavailable` → `proveedor_no_disponible`,
   `rate_limit` → `limite_de_uso`, `timeout` → `timeout`,
   `format` → `error_interno`), nunca el texto crudo de la excepción.
4. **Validación de workspace antes de abrir el stream.** `GET .../config`,
   `GET .../documents` y `POST .../chat` llaman primero a
   `load_workspace_config(workspace_id)` y devuelven 404 si no existe —
   para `/chat` esto pasa antes de abrir el `EventSourceResponse`.
5. **Dependencias con `lru_cache`, no `lifespan`.** `get_chunker`,
   `get_embedder`, `get_vector_store`, `get_llm_provider`,
   `get_db_connection` (en `api/deps.py`) son funciones con
   `functools.lru_cache`: construyen el objeto real una sola vez, en la
   primera petición real. Los tests las sustituyen con
   `app.dependency_overrides` sin construir nunca `LocalEmbedder` ni
   necesitar `GEMINI_API_KEY` real.

Verificado en el venv instalado: `EventSourceResponse` de `sse-starlette`
acepta un generador asíncrono de `dict`, pero el campo `data` se
convierte con `str(...)`, no con `json.dumps` — cada payload se serializa
a JSON a mano antes de yield.

## Diseño

### `backend/app/api/deps.py`

```python
@lru_cache
def get_settings() -> Settings: return Settings()
@lru_cache
def get_chunker() -> ParagraphChunker: return ParagraphChunker()
@lru_cache
def get_embedder() -> LocalEmbedder: return LocalEmbedder(get_settings().embeddings_model)
@lru_cache
def get_vector_store() -> ChromaVectorStore: return ChromaVectorStore(get_settings().data_dir / "chroma")
@lru_cache
def get_llm_provider() -> GeminiProvider:
    s = get_settings()
    return GeminiProvider(api_key=s.gemini_api_key, model=s.gemini_model)
@lru_cache
def get_db_connection():
    return connect(get_settings().data_dir / "app.db")
```

### `backend/app/api/health.py`
`GET /health` → `{"status": "ok"}`.

### `backend/app/api/config.py`
`GET /workspaces/{workspace_id}/config` → `load_workspace_config`, 404
con `WorkspaceNotFoundError`.

### `backend/app/api/documents.py`
`GET /workspaces/{workspace_id}/documents` → valida workspace (404 si no
existe), luego `list_documents(conn, workspace_id)`. `DocumentOut`
(pydantic, local al fichero) mirroring `DocumentRecord`.

### `backend/app/api/chat.py`

```python
class ChatRequest(BaseModel):
    pregunta: str

@router.post("/workspaces/{workspace_id}/chat")
async def chat(workspace_id, body: ChatRequest, chunker=Depends(...), embedder=Depends(...),
                vector_store=Depends(...), llm_provider=Depends(...)):
    try:
        config = load_workspace_config(workspace_id)
    except WorkspaceNotFoundError:
        raise HTTPException(404, "Workspace no encontrado")
    return EventSourceResponse(_events(workspace_id, body.pregunta, config, chunker, embedder, vector_store, llm_provider))

async def _events(workspace_id, pregunta, config, chunker, embedder, vector_store, llm_provider):
    try:
        result = await asyncio.to_thread(run_chat, workspace_id, pregunta, config, embedder, vector_store, llm_provider)
    except LLMError as exc:
        yield {"event": "error", "data": json.dumps(_error_payload(exc))}
        yield {"event": "done", "data": json.dumps({"status": "error"})}
        return

    if result.status == "sin_informacion":
        yield {"event": "result", "data": json.dumps({"status": "sin_informacion", "message": result.respuesta})}
        yield {"event": "done", "data": json.dumps({"status": "sin_informacion"})}
        return

    for piece in _chunk_words(result.respuesta):
        yield {"event": "token", "data": json.dumps({"text": piece})}

    yield {"event": "sources", "data": json.dumps({
        "afirmaciones": [{"texto": a.texto, "fuentes": a.fuentes} for a in result.afirmaciones],
        "fragmentos": [{"id": f.id, "fichero": f.chunk.file_name, "pagina": f.chunk.page_number,
                         "apartado": f.chunk.section, "texto": f.chunk.text} for f in result.fragments],
    })}
    yield {"event": "metrics", "data": json.dumps({"provider": result.provider, "model": result.model, "latency_ms": result.latency_ms})}
    yield {"event": "done", "data": json.dumps({"status": "ok"})}
```

### `backend/app/main.py`

```python
app = FastAPI(title="Asistente RAG de negocios")
app.include_router(health.router)
app.include_router(config.router)
app.include_router(documents.router)
app.include_router(chat.router)
```

## Tests (`backend/tests/api/`)

Todos sustituyen las dependencias reales por dobles vía
`app.dependency_overrides`:

- `test_health.py`, `test_config.py`, `test_documents.py`, `test_chat.py`
  (ok/sin_informacion/error-sin-fuga/404) — ver diseño completo arriba.

## Verificación

```bash
cd backend
../.venv/Scripts/python.exe -m pytest tests/api/ -v
../.venv/Scripts/python.exe -m pytest -q
```

Demo real: `uvicorn app.main:app` real + `curl -N` a `/chat` con una
pregunta real, más `/health` y `/config`.

### Archivos críticos
- `backend/app/main.py`
- `backend/app/api/deps.py`
- `backend/app/api/health.py`
- `backend/app/api/config.py`
- `backend/app/api/documents.py`
- `backend/app/api/chat.py`
- `backend/tests/api/test_health.py`
- `backend/tests/api/test_config.py`
- `backend/tests/api/test_documents.py`
- `backend/tests/api/test_chat.py`

## Bug real encontrado durante los tests

Las conexiones SQLite no se pueden compartir entre hilos por defecto, y
FastAPI despacha las dependencias síncronas en un threadpool — los tests
de `test_documents.py`/`test_chat.py` fallaban con
`sqlite3.ProgrammingError: SQLite objects created in a thread can only be
used in that same thread`. Corregido en `services/db.py` con
`check_same_thread=False`.

## Revisión (`revisor-aislamiento`)

Sin fugas reales: validación de `workspace_id` correcta y anterior a
tocar Chroma/SQLite/LLM en las tres rutas, `_error_payload` nunca incluye
`str(excepción)`, sin credenciales expuestas en `/config`, CORS ausente
es la postura más restrictiva (aceptable sin frontend todavía). Dos
hallazgos de robustez (no de fuga), ambos corregidos:

- **Excepciones no-`LLMError` en `_chat_events` no generaban un evento
  SSE controlado** (se propagaban fuera del generador sin `error`/`done`,
  rompiendo el contrato de terminar siempre en `done`). Añadido un
  `except Exception` genérico con el mismo mensaje fijo `error_interno`,
  con test de regresión
  `test_chat_non_llm_error_still_produces_controlled_error_event`.
- **`get_db_connection` era un singleton de proceso (`lru_cache`)
  compartido entre threads.** No es una fuga entre workspaces (todas las
  consultas ya filtran por `workspace_id`), pero sí un riesgo de
  integridad transaccional si dos peticiones concurrentes entrelazan
  `execute()`/`commit()` sobre la misma conexión. Cambiado a una
  dependencia con `yield` que abre y cierra una conexión nueva por
  petición (patrón idiomático de FastAPI), manteniendo
  `check_same_thread=False` como red de seguridad adicional.

Pendiente, no bloqueante: no existe un `backend/tests/test_isolation.py`
único que agrupe las pruebas cross-workspace (hoy están repartidas entre
`tests/stores/test_chroma.py`, `tests/api/test_chat.py` y
`tests/api/test_documents.py`); nota sobre falta de autenticación por
workspace, fuera de alcance de las reglas actuales del MVP.
