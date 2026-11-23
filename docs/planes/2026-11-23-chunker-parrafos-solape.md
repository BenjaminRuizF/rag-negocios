# Chunker: fragmentación por párrafos con solape

- **Fecha de aprobación:** 2026-11-23
- **Commit:** `00e8cf6` — Chunker por parrafos con solape

## Contexto

Con los cinco contratos de `core/interfaces/` y el lector de PDF ya
implementados y en `master`, el siguiente punto de extensión del SDD (tabla
5.3) es el chunking: `split(pages) -> chunks`, "por párrafos con solape"
para el MVP. Esto desbloquea más adelante el embedder (que consume
`list[Chunk]`) y la ingesta completa.

El contrato `Chunker.split(pages: list[Page]) -> list[Chunk]` y los modelos
`Page`/`Chunk` ya existen (`backend/app/core/interfaces/chunker.py`,
`backend/app/schemas/ingestion.py`) — no se tocan. `Chunk.position` es un
entero 0-based sin usar todavía; aquí se define cómo se rellena.

Este bloque **no incluye**: lectura de `config.yaml` (no existe
`core/config.py` todavía, así que `tamano_fragmento`/`solape` no se leen de
ahí; el chunker recibe esos valores como parámetros propios en inglés,
con los mismos valores por defecto que el ejemplo del SDD: 800/100), ni
registro en `core/registry.py` — con una sola implementación de chunker no
hay nada que despachar (a diferencia de los lectores, que sí varían por
extensión); añadir ese registro ahora sería la abstracción especulativa que
el SDD prohíbe explícitamente en 5.3.

## Diseño

### `backend/app/chunkers/paragraph.py`

```python
class ParagraphChunker(Chunker):
    def __init__(self, chunk_size: int = 800, overlap: int = 100) -> None:
        if overlap < 0 or overlap >= chunk_size:
            raise ValueError("overlap must be >= 0 and < chunk_size")
        self.chunk_size = chunk_size
        self.overlap = overlap

    def split(self, pages: list[Page]) -> list[Chunk]:
        ...
```

- Cada `Page` se trocea **de forma independiente** (un chunk nunca mezcla
  texto de dos páginas): así `page_number`/`section` del chunk es siempre
  exacto, sin ambigüedad, cumpliendo 8.5 ("para PDF se conservará la
  página de origen").
- Dentro de una página: se separa en párrafos (`"\n\n"`), se empaquetan
  greedily hasta `chunk_size` caracteres. Al cerrar un chunk porque el
  siguiente párrafo no cabe, el nuevo chunk arranca con un solape: las
  últimas palabras completas del chunk anterior que quepan en `overlap`
  caracteres (nunca un corte de caracteres a mitad de palabra).
- Un párrafo individual más largo que `chunk_size` se trocea por palabras
  (nunca corta una palabra), para no romper el invariante de tamaño máximo
  por un párrafo atípicamente largo.
- `position` es un contador 0-based global, consecutivo a través de todas
  las páginas del documento (no se reinicia por página).
- `file_name` y `section` del chunk se copian tal cual de la `Page` de
  origen; no se inventan.
- Página sin párrafos tras el `strip()` (no debería ocurrir: el loader ya
  filtra páginas vacías) simplemente no aporta chunks, sin error — el
  chunker no re-valida lo que el loader ya garantiza.

`backend/app/chunkers/__init__.py` vacío.

### Tests — `backend/tests/chunkers/test_paragraph.py`

- Un párrafo corto en una página → un único chunk con el texto exacto.
- Varios párrafos que superan `chunk_size` → más de un chunk, con tokens
  únicos compartidos entre el final de un chunk y el principio del
  siguiente (solape real, verificado sin depender de cortes exactos de
  caracteres).
- `page_number`, `file_name` y `section` del chunk coinciden con los de la
  `Page` de origen.
- `position` es 0,1,2... consecutivo a través de varias páginas.
- Un párrafo más largo que `chunk_size` se trocea por palabras sin cortar
  ninguna y sin superar el tamaño máximo.
- El constructor lanza `ValueError` si `overlap >= chunk_size` o
  `overlap < 0`.

## Verificación

```bash
cd backend
../.venv/Scripts/python.exe -m pytest tests/chunkers/test_paragraph.py -v
```

Además, comprobación manual encadenando `PdfLoader` → `ParagraphChunker`
sobre `tests/fixtures/sample.pdf`, con `chunk_size` pequeño para forzar el
troceo y ver el solape real por palabras entre chunks consecutivos.

### Archivos críticos
- `backend/app/chunkers/paragraph.py`
- `backend/tests/chunkers/test_paragraph.py`
