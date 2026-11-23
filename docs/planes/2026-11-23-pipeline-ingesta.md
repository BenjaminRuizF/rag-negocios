# Pipeline de ingesta (`rag/ingestion.py`)

- **Fecha de aprobación:** 2026-11-23
- **Commit:** (pendiente)

## Contexto

Lector, chunker, embedder y vector store ya existen por separado; cada
bloque anterior los encadenaba a mano en una demo de terminal. Toca
formalizar esa cadena en `backend/app/rag/ingestion.py` (primer fichero
del paquete `rag/`, según la estructura del SDD), que es justo lo que
pide el SDD en "Primeros pasos": "construir primero un prototipo por
terminal: ingesta, recuperación...".

Este bloque **no incluye**:
- **SQLite ni estados de documento** (`PENDING`/`PROCESSING`/`INDEXED`/
  `ERROR`, hash de contenido, dedupe de versiones idénticas — SDD 8.1/8.2
  puntos 2-5, 11-12). No existe `core/config.py` ni capa de persistencia
  de documentos todavía; son del bloque de backend/API.
- **Lectores DOCX/TXT/Markdown.** Siguen sin existir — solo PDF. Como
  `workspaces/*/docs/` ya tiene ficheros en varios formatos (del bloque
  de documentos sintéticos), la ingesta por lote debe convivir con eso
  sin romperse: ver más abajo.
- **`retrieval.py`.** La verificación de este bloque hace una búsqueda
  real para demostrar que la ingesta sirve para algo, pero el módulo de
  recuperación formal es el siguiente bloque.

## Diseño

### `backend/app/rag/ingestion.py`

Dos funciones, sin estado propio — reciben las piezas ya construidas
(`chunker`, `embedder`, `vector_store`) en vez de instanciarlas, igual que
ya se hace en las demos manuales de bloques anteriores:

```python
def ingest_document(
    workspace_id: str,
    document_id: str,
    file: Path,
    chunker: Chunker,
    embedder: Embedder,
    vector_store: VectorStore,
) -> int:
    """Carga, trocea, vectoriza e indexa un documento. Devuelve el nº de chunks.

    Propaga ValueError (extensión sin lector registrado) y LoaderError
    (no se pudo extraer texto) tal cual — es responsabilidad de quien
    llama decidir qué hacer con un fallo de un documento concreto.
    """
    loader = get_loader(file)
    pages = loader.load(file)
    chunks = chunker.split(pages)
    vectors = embedder.embed_documents([c.text for c in chunks])
    vector_store.add(workspace_id, document_id, chunks, vectors)
    return len(chunks)


@dataclass
class FileIngestionResult:
    file_name: str
    chunks_indexed: int | None  # None si falló
    error: str | None  # mensaje si falló, si no None


def ingest_workspace(
    workspace_id: str,
    docs_dir: Path,
    chunker: Chunker,
    embedder: Embedder,
    vector_store: VectorStore,
) -> list[FileIngestionResult]:
    """Ingesta todos los ficheros de docs_dir; un fallo no aborta el resto."""
    results = []
    for file in sorted(p for p in docs_dir.iterdir() if p.is_file()):
        try:
            count = ingest_document(workspace_id, file.stem, file, chunker, embedder, vector_store)
            results.append(FileIngestionResult(file.name, count, None))
        except (ValueError, LoaderError) as exc:
            results.append(FileIngestionResult(file.name, None, str(exc)))
    return results
```

- **`document_id = file.stem`** (nombre sin extensión): sin SQLite ni
  hash de contenido todavía, es el identificador determinista más simple
  dentro de una carpeta `docs/` (dos ficheros no pueden compartir nombre
  en la misma carpeta). Se documenta como provisional: cuando exista la
  capa de persistencia de documentos, ese bloque decidirá el id real.
- **`ingest_document` deja propagar el error; `ingest_workspace` lo
  captura por fichero y sigue con el resto.** Hoy mismo hace falta: de
  los 9 ficheros por negocio generados en el bloque anterior, solo 3 son
  PDF — los otros 6 (DOCX/MD/TXT) no tienen lector registrado todavía, y
  `ingest_workspace` debe indexar los PDF igualmente en vez de abortar
  todo el workspace por un `ValueError` de extensión no soportada. Es un
  caso real, no especulativo: se reproduce con los datos que ya existen
  en el repo.
- Nada de `rag/retrieval.py`, `prompting.py`, etc. todavía:
  `backend/app/rag/__init__.py` vacío junto a `ingestion.py`.

### Tests — `backend/tests/rag/test_ingestion.py`

Usan un `ChromaVectorStore(tmp_path)` real y el `ParagraphChunker` real,
pero un **doble de prueba para `Embedder`** (misma razón que en
`tests/embeddings/test_local.py`: cargar el modelo real en cada test de
orquestación sería lento y no aporta nada a lo que se está probando aquí,
que es el cableado, no la calidad semántica).

1. `test_ingest_document_indexes_and_returns_chunk_count` — sobre
   `tests/fixtures/sample.pdf`, compara el recuento devuelto con
   `len(chunker.split(pages))` y comprueba con `vector_store.search` que
   los chunks quedaron indexados en el workspace correcto, con el texto
   esperado.
2. `test_ingest_document_propagates_unsupported_extension` — un fichero
   `.docx` cualquiera (sin lector) debe lanzar `ValueError` desde
   `ingest_document` directamente (no capturado).
3. `test_ingest_workspace_skips_unsupported_files_without_aborting` — un
   directorio temporal con una copia de `sample.pdf` + un `.docx` vacío:
   el resultado debe tener `chunks_indexed` > 0 para el PDF y un
   `FileIngestionResult` con `error` no nulo (y `chunks_indexed is None`)
   para el DOCX, sin que la excepción interrumpa el PDF.
4. `test_ingest_workspace_returns_one_result_per_file` — comprueba que el
   número de resultados coincide con el número de ficheros del
   directorio, en el mismo orden (`sorted`).

## Verificación

```bash
cd backend
../.venv/Scripts/python.exe -m pytest tests/rag/test_ingestion.py -v
../.venv/Scripts/python.exe -m pytest -q   # suite completa
```

Demo manual real (prototipo de terminal que pide el SDD): con
`LocalEmbedder` y `ChromaVectorStore` reales apuntando a una carpeta
temporal, `ingest_workspace` sobre `workspaces/gimnasio-demo/docs/` y
`workspaces/academia-demo/docs/`, imprimiendo qué ficheros se indexaron y
cuáles se omitieron (deberían omitirse los 6 no-PDF de cada negocio).
Después, una búsqueda real (`vector_store.search`, sin pasar aún por un
`retrieval.py` formal) para confirmar que "¿cuánto cuesta la matrícula?"
en `gimnasio-demo` sigue devolviendo el dato de FitZone.

### Archivos críticos
- `backend/app/rag/ingestion.py`
- `backend/tests/rag/test_ingestion.py`
