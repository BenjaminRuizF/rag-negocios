# SQLite: workspaces, documentos y estados de ingesta

- **Fecha de aprobación:** 2026-11-23
- **Commit:** (pendiente)

## Contexto

Tercer sub-bloque de "API y SSE". SDD 8.1 pide dos tablas en SQLite
(`Workspace`: ID, nombre, ruta de configuración; `Documento`: ID,
workspace, nombre, hash, páginas, estado, fecha) y 8.2 describe el flujo
de ingesta con estados `PENDING → PROCESSING → INDEXED/ERROR`, hash de
contenido y "comprobar si existe una versión idéntica ya indexada" (no
reprocesar un fichero sin cambios).

Nuevo paquete `backend/app/services/` (ya previsto vacío en la
estructura del SDD, sección 16) — tres ficheros pequeños, cada uno con
una responsabilidad:
- `db.py`: conexión SQLite + esquema.
- `documents.py`: `DocumentRecord` + CRUD de la tabla `documentos`.
- `workspaces.py`: alta/consulta mínima de la tabla `workspaces`.

**Decisiones de diseño:**

1. **Sin `PRAGMA foreign_keys` ni `REFERENCES` real entre las dos
   tablas.** Forzar la FK obligaría a registrar el workspace en SQLite
   antes de poder ingerir un documento, acoplando `ingest_document` a
   `WorkspaceConfig` solo para satisfacer la base de datos — cuando la
   identidad real del workspace ya se valida en el filesystem
   (`load_workspace_config`, bloque anterior). Las dos tablas quedan
   independientes, unidas solo por convención (`workspace_id` como texto
   en ambas), SDD no exige integridad referencial a nivel de SQLite.
2. **Solo se integra la tabla `documentos` en `rag/ingestion.py`.** La
   tabla `workspaces` (pensada para `GET/POST /workspaces`, SDD 10) no
   tiene todavía ningún consumidor real sin la capa `api/` (sub-bloque
   4) — se implementa con su propia función (`sync_workspace`, a partir
   de un `WorkspaceConfig` ya cargado) pero no se llama desde la
   ingesta.
3. **`PENDING`/`PROCESSING` son estados reales pero efímeros hoy.** Con
   ingesta síncrona (sin API aún), nadie puede "ver" el documento en
   `PROCESSING` entre medias — se escriben igualmente porque es lo que
   pide el SDD 8.2, y se volverán observables de verdad en el
   sub-bloque de API (petición + polling).
4. **Dedup por hash cambia el contrato de `ingest_document`**: añade un
   parámetro obligatorio `conn: sqlite3.Connection`, y ahora puede
   devolver `0` sin error cuando el fichero no ha cambiado desde la
   última vez que se indexó con éxito.

Este bloque **no incluye** `api/` ni SSE (sub-bloque 4), ni mover la
"ruta de configuración"/"nombre" del workspace a nada más allá de lo que
ya existe en `config.yaml`.

## Diseño

### `backend/app/services/db.py`

```python
def connect(db_path: str | Path) -> sqlite3.Connection:
    path_str = str(db_path)
    if path_str != ":memory:":
        Path(path_str).parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(path_str)
    conn.row_factory = sqlite3.Row
    _init_schema(conn)
    return conn

def _init_schema(conn: sqlite3.Connection) -> None:
    conn.executescript("""
        CREATE TABLE IF NOT EXISTS workspaces (
            id TEXT PRIMARY KEY,
            nombre TEXT NOT NULL,
            ruta_configuracion TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS documentos (
            id TEXT NOT NULL,
            workspace_id TEXT NOT NULL,
            nombre TEXT NOT NULL,
            hash TEXT NOT NULL,
            paginas INTEGER,
            estado TEXT NOT NULL,
            fecha TEXT NOT NULL,
            detalle_error TEXT,
            PRIMARY KEY (workspace_id, id)
        );
    """)
    conn.commit()
```

### `backend/app/services/documents.py`

```python
EstadoDocumento = Literal["PENDING", "PROCESSING", "INDEXED", "ERROR"]

@dataclass
class DocumentRecord:
    id: str
    workspace_id: str
    nombre: str
    hash: str
    paginas: int | None
    estado: EstadoDocumento
    fecha: str
    detalle_error: str | None = None

def get_document(conn, workspace_id: str, document_id: str) -> DocumentRecord | None: ...
def upsert_document(conn, record: DocumentRecord) -> None: ...
def list_documents(conn, workspace_id: str) -> list[DocumentRecord]: ...
def delete_document(conn, workspace_id: str, document_id: str) -> None: ...
```

### `backend/app/services/workspaces.py`

```python
@dataclass
class WorkspaceRecord:
    id: str
    nombre: str
    ruta_configuracion: str

def sync_workspace(conn, workspace_id: str, config_path: Path) -> None: ...
def get_workspace(conn, workspace_id: str) -> WorkspaceRecord | None: ...
```

### `backend/app/rag/ingestion.py` (modificado)

```python
def _hash_file(file: Path) -> str:
    return hashlib.sha256(file.read_bytes()).hexdigest()

def ingest_document(
    workspace_id, document_id, file, chunker, embedder, vector_store, conn,
) -> int:
    content_hash = _hash_file(file)
    existing = get_document(conn, workspace_id, document_id)
    if existing and existing.hash == content_hash and existing.estado == "INDEXED":
        return 0

    now = datetime.now(timezone.utc).isoformat()
    upsert_document(conn, DocumentRecord(document_id, workspace_id, file.name, content_hash, None, "PENDING", now))
    upsert_document(conn, DocumentRecord(document_id, workspace_id, file.name, content_hash, None, "PROCESSING", now))
    try:
        loader = get_loader(file)
        pages = loader.load(file)
        chunks = chunker.split(pages)
        vectors = embedder.embed_documents([c.text for c in chunks])
        vector_store.add(workspace_id, document_id, chunks, vectors)
    except (ValueError, LoaderError) as exc:
        upsert_document(conn, DocumentRecord(document_id, workspace_id, file.name, content_hash, None, "ERROR", now, str(exc)))
        raise

    upsert_document(conn, DocumentRecord(document_id, workspace_id, file.name, content_hash, len(pages), "INDEXED", now))
    return len(chunks)
```

## Tests

- `tests/services/test_db.py`, `test_documents.py`, `test_workspaces.py`.
- `tests/rag/test_ingestion.py` ampliado: estado `INDEXED` tras indexar,
  dedup (segunda llamada sin cambios devuelve `0` y no reinvoca al
  embedder), reprocesa si cambia el contenido, estado `ERROR` con
  `detalle_error` si falla el lector.

## Verificación

```bash
cd backend
../.venv/Scripts/python.exe -m pytest tests/services/ tests/rag/test_ingestion.py -v
../.venv/Scripts/python.exe -m pytest -q
```

Demo real: `ingest_workspace` dos veces seguidas contra la misma base
SQLite, comprobando que la segunda pasada omite los ficheros sin
cambios.

### Archivos críticos
- `backend/app/services/db.py`
- `backend/app/services/documents.py`
- `backend/app/services/workspaces.py`
- `backend/app/rag/ingestion.py`
- `backend/tests/services/test_db.py`
- `backend/tests/services/test_documents.py`
- `backend/tests/services/test_workspaces.py`
- `backend/tests/rag/test_ingestion.py`

## Revisión (`revisor-aislamiento`)

Sin hallazgos de severidad media o alta: el aislamiento por `WHERE
workspace_id = ?` es correcto en las cuatro funciones de
`documents.py`/`workspaces.py`, el `ON CONFLICT(workspace_id, id)` del
upsert coincide con la PK compuesta (verificado empíricamente con el
mismo `document_id` "tarifas" en dos workspaces), el dedup por hash en
`ingest_document` siempre filtra por `workspace_id` recibido, y todas las
consultas usan parámetros (sin inyección SQL). Única recomendación
aplicada: test añadido
`test_ingest_document_tracks_state_independently_per_workspace` (mismo
`document_id` en dos workspaces con contenido distinto, ninguno se salta
por el hash del otro). Nota informativa para el futuro bloque de API: el
`detalle_error` guardado queda correctamente filtrado por
`(workspace_id, id)`, así que un futuro `GET /workspaces/{id}/documents`
no mezclaría errores entre negocios siempre que valide el `workspace_id`
del path contra el backend, no contra el cliente.
