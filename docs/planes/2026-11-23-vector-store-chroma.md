# Vector store Chroma

- **Fecha de aprobación:** 2026-11-23
- **Commit:** (pendiente)

## Contexto

Con lector, chunker y embedder ya implementados, toca el último punto de
extensión antes de poder montar la ingesta: `stores/chroma.py`, el
`VectorStore` de Chroma en modo persistente (SDD 8.6: `PersistentClient`,
carpeta excluida del repo — `data/` ya está en `.gitignore`).

Esta es la pieza donde se juega la regla que no se rompe del proyecto:
**filtro de workspace obligatorio en toda búsqueda, inserción y borrado**.
El contrato `VectorStore` (`backend/app/core/interfaces/vectorstore.py`)
ya obliga a pasar `workspace_id` como primer parámetro en los tres
métodos, pero eso no evita un bug de implementación si todo vive en una
única colección de Chroma filtrada por metadato `where={"workspace_id":...}`
— un filtro olvidado en una sola línea sería una fuga real.

**Decisión de diseño: una colección de Chroma por workspace**
(`workspace_<id>`), no una colección compartida con filtro de metadato.
Así el aislamiento es estructural, no solo lógico: es físicamente
imposible que `search` de un workspace devuelva fragmentos de otro, porque
ni siquiera están en la misma colección. Tras implementar, uso
obligatoriamente el subagente `revisor-aislamiento` (regla de
`CLAUDE.md` para cambios en `stores/`).

Este bloque **no incluye** `core/config.py` (la ruta de persistencia se
recibe como parámetro del constructor, no se lee de `.env` aquí) ni
`rag/ingestion.py` (el pipeline que encadena todo, incluida la estrategia
de reindexación de 8.2, es el siguiente bloque).

## Diseño

### `backend/app/stores/chroma.py`

```python
class ChromaVectorStore(VectorStore):
    def __init__(self, persist_directory: str | Path) -> None:
        self._client = chromadb.PersistentClient(path=str(persist_directory))

    def _collection(self, workspace_id: str):
        return self._client.get_or_create_collection(
            name=f"workspace_{workspace_id}",
            metadata={"hnsw:space": "cosine"},  # SDD: metrica cosine
        )

    def add(self, workspace_id, document_id, chunks, vectors) -> None:
        collection = self._collection(workspace_id)
        collection.upsert(
            ids=[f"{document_id}:{chunk.position}" for chunk in chunks],
            embeddings=vectors,
            documents=[chunk.text for chunk in chunks],
            metadatas=[_chunk_metadata(document_id, chunk) for chunk in chunks],
        )

    def search(self, workspace_id, query_vector, top_k) -> list[tuple[Chunk, float]]:
        collection = self._collection(workspace_id)
        if collection.count() == 0:
            return []
        result = collection.query(query_embeddings=[query_vector], n_results=top_k)
        return [
            (_chunk_from_result(doc, meta), distance)
            for doc, meta, distance in zip(
                result["documents"][0], result["metadatas"][0], result["distances"][0]
            )
        ]

    def delete(self, workspace_id, document_id) -> None:
        self._collection(workspace_id).delete(where={"document_id": document_id})
```

- **Colección por workspace**: `name=f"workspace_{workspace_id}"`. Se
  crea sola la primera vez (`get_or_create_collection`); nunca se listan
  ni se recorren colecciones de otros workspaces.
- **Métrica**: `hnsw:space: "cosine"` en la colección, acorde al
  `metrica: cosine` de `config.yaml` (SDD) y a que `LocalEmbedder` ya
  normaliza los vectores. El segundo elemento de la tupla que devuelve
  `search` es la **distancia coseno** de Chroma (0 = idéntico, más alto =
  menos parecido) — se documenta así en el docstring para que quien la
  use (umbral de suficiencia, 8.4) sepa que es una distancia, no una
  similitud.
- **IDs deterministas**: `f"{document_id}:{chunk.position}"`. Permite usar
  `upsert` (inserta o reemplaza) en vez de `add`, para que reindexar el
  mismo documento no duplique fragmentos. La estrategia completa de
  reindexado (8.2: no mezclar fragmentos antiguos y nuevos a medio
  proceso) es responsabilidad del futuro pipeline de ingesta, no de esta
  pieza de almacenamiento.
- **Metadatos por fragmento** (`_chunk_metadata`): `document_id`,
  `file_name`, `position` siempre; `page_number` y `section` solo si no
  son `None` — Chroma no admite `None` como valor de metadato. Al
  reconstruir el `Chunk` en `search` (`_chunk_from_result`), los campos
  ausentes se recuperan como `None` con `metadata.get(...)`, preservando
  el contrato exacto de `Chunk`.
- **Colección vacía**: `search` sobre un workspace sin documentos
  indexados devuelve `[]` en vez de dejar que Chroma lance su propia
  excepción interna — es un caso real y probable (workspace recién creado)
  y mantiene el comportamiento predecible para quien construya la
  abstención sobre "sin evidencia suficiente" (8.4).
- `backend/app/stores/__init__.py` vacío.

### Tests — `backend/tests/stores/test_chroma.py`

Todos usan un `persist_directory` en `tmp_path` (aislado, no toca
`data/` real). Casos:

1. **Round-trip básico**: `add` + `search` en el mismo workspace devuelve
   el `Chunk` con el mismo texto y metadatos (`file_name`, `page_number`,
   `section`, `position`).
2. **Aislamiento entre workspaces** (el test que más importa aquí):
   se indexan chunks en `workspace_id="a"` y se busca en
   `workspace_id="b"` — debe devolver `[]`, nunca fragmentos de `a`.
3. **`delete` es selectivo**: con dos documentos en el mismo workspace,
   borrar uno no afecta a los fragmentos del otro.
4. **`top_k` limita los resultados**: más chunks indexados que `top_k`
   pedidos, se devuelven como máximo `top_k`.
5. **`page_number`/`section` en `None` sobreviven el round-trip** (no se
   convierten en la cadena `"None"` ni desaparecen).

## Verificación

```bash
cd backend
../.venv/Scripts/python.exe -m pytest tests/stores/test_chroma.py -v
../.venv/Scripts/python.exe -m pytest -q   # suite completa
```

Demo manual: indexar los chunks reales de `tarifas.pdf` de
`gimnasio-demo` y de `academia-demo` en dos workspaces distintos de un
`ChromaVectorStore` temporal, buscar "¿cuánto cuesta la matrícula?" en el
workspace del gimnasio y comprobar que el resultado más relevante es de
FitZone (30 €), nunca de LinguaViva (50 €) — aislamiento real, no solo en
el test.

Tras implementar: pasar el subagente `revisor-aislamiento` sobre
`backend/app/stores/chroma.py` y sus tests, por regla de `CLAUDE.md`.

### Archivos críticos
- `backend/app/stores/chroma.py`
- `backend/tests/stores/test_chroma.py`

## Revisión (`revisor-aislamiento`)

No encontró fuga real entre workspaces (verificado empíricamente, no solo
por lectura): el diseño de colección por workspace es estructuralmente
sólido, incluida la colisión de mayúsculas/minúsculas y el prefijo
`workspace_`. Sí encontró un bug de corrección real, corregido antes de
comitear:

- **Fragmentos huérfanos al reindexar con menos chunks.** `add` solo
  hacía `upsert` de los ids de la llamada actual; si un documento se
  reindexaba con menos fragmentos que su versión anterior, los sobrantes
  quedaban recuperables en `search` para siempre. Corregido: `add` ahora
  borra primero los ids de ese `document_id` que ya no están en el nuevo
  conjunto, antes de hacer `upsert`. Test de regresión añadido:
  `test_add_replaces_stale_chunks_when_reindexing_with_fewer_chunks`.
- Test añadido para cubrir el caso más representativo de aislamiento que
  faltaba: mismo `document_id` en dos workspaces distintos, `delete` en
  uno no debe afectar al otro
  (`test_delete_does_not_cross_workspaces_with_same_document_id`).
- Pendiente para cuando exista `api/`: `workspace_id` no se valida en esta
  pieza (por diseño: SDD dice que el workspace se valida en el backend);
  si una excepción cruda de Chroma llegara sin traducir a una respuesta
  HTTP, podría filtrar detalles internos — a resolver en esa capa, no
  aquí. Documentado en el docstring de `ChromaVectorStore`.
