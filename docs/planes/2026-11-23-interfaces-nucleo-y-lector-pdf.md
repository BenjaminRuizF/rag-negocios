# Interfaces del núcleo RAG + lector de PDF

- **Fecha de aprobación:** 2026-11-23
- **Commit:** `657c1fb` — Interfaces del núcleo y lector de PDF

## Contexto

Siguiendo el "primer prompt sugerido" del SETUP y la sección 5.3 del SDD, el
siguiente bloque del calendario (16-18 nov) es construir los puntos de
extensión del núcleo: los cinco contratos de `core/interfaces/` (lector,
chunking, embeddings, vector store, LLM) y la primera implementación
concreta de uno de ellos (el lector de PDF), con su test. Esto desbloquea
poder implementar DOCX/TXT, el chunker, el embedder y el adaptador Gemini
como piezas intercambiables sin tocar el núcleo (H1/H2 del SDD).

El repo está vacío en estos directorios (confirmado por exploración): no hay
código previo que respetar ni contradecir. `backend/requirements.lock` ya
fija `pypdf==7.1.1`, `pydantic==2.14.4`, `pytest==9.2.0`.

Este bloque **no incluye**: chunker/embedder/vectorstore/LLM
*implementados* (solo sus contratos), lectores DOCX/TXT, wiring de FastAPI,
ni `config.yaml` de los workspaces.

## Diseño

### 1. Modelos compartidos — `backend/app/schemas/`

`backend/app/schemas/ingestion.py` (pydantic, inglés, tipado completo):

```python
class Page(BaseModel):
    text: str
    file_name: str
    page_number: int | None = None   # 1-based, PDF
    section: str | None = None       # encabezados, DOCX/Markdown (futuro)

class Chunk(BaseModel):
    text: str
    file_name: str
    page_number: int | None = None
    section: str | None = None
    position: int                    # orden 0-based dentro del documento
```

`Chunk` no lleva `id` ni `document_id`/`workspace_id` todavía: esos
identificadores se generan en el backend (regla del SDD), en la capa que
orqueste ingesta — no existe aún, no se inventa aquí.

`backend/app/schemas/llm.py` — mirror exacto del contrato ya fijado en
`CLAUDE.md` (no se rediseña):

```python
class Message(BaseModel):
    role: Literal["system", "user", "assistant"]
    content: str

class GenerationOptions(BaseModel):
    temperature: float | None = None
    max_output_tokens: int | None = None
    timeout_seconds: float | None = None

class LLMResponse(BaseModel):
    text: str
    provider: str
    model: str
    input_tokens: int | None   # None si el proveedor no lo informa, nunca 0
    output_tokens: int | None
    finish_reason: str | None
    latency_ms: float
```

`backend/app/schemas/__init__.py` vacío.

### 2. `backend/app/core/interfaces/` — cinco contratos

**ABC, no Protocol**: el registry instancia clases concretas por
identificador; `ABC` da un `TypeError` inmediato si falta un método, lo que
importa más que el structural typing sin un type-checker en CI.

- **`loader.py`**: `LoaderError(Exception)`; `Loader(ABC)` con
  `load(self, file: Path) -> list[Page]`. Debe lanzar `LoaderError` si no
  puede extraer texto; nunca devolver `[]` en silencio. Sin imports de SDKs.
- **`chunker.py`**: `Chunker(ABC)` con `split(self, pages: list[Page]) -> list[Chunk]`.
- **`embedder.py`**: dos métodos explícitos, no un flag de modo —
  `embed_documents(self, texts: list[str]) -> list[list[float]]` y
  `embed_query(self, text: str) -> list[float]`. Evita que un typo en un
  string ("querry") rompa silenciosamente el prefijo `passage:`/`query:`
  obligatorio (SDD 8.6); el prefijo real se aplica en la implementación
  concreta de `embeddings/`, no aquí.
- **`vectorstore.py`**: `VectorStore(ABC)` con `workspace_id` como primer
  parámetro obligatorio en los tres métodos — hace estructuralmente
  imposible llamar sin filtro de workspace (RNF1):
  - `add(self, workspace_id: str, document_id: str, chunks: list[Chunk], vectors: list[list[float]]) -> None`
  - `search(self, workspace_id: str, query_vector: list[float], top_k: int) -> list[tuple[Chunk, float]]`
  - `delete(self, workspace_id: str, document_id: str) -> None`
- **`llm.py`**: `LLMErrorKind(str, Enum)` con `auth/rate_limit/timeout/unavailable/format`;
  `LLMError(Exception)`; `LLMProvider(ABC)` con
  `generate(self, messages: list[Message], options: GenerationOptions) -> LLMResponse`
  y `stream(self, messages: list[Message], options: GenerationOptions) -> Iterator[str]`.
  Sin import de `google.genai` ni ningún SDK.

`backend/app/core/interfaces/__init__.py` y `backend/app/core/__init__.py`
vacíos.

### 3. `backend/app/core/registry.py` — mínimo, solo lectores

```python
_LOADERS: dict[str, type[Loader]] = {}

def register_loader(extension: str, loader_cls: type[Loader]) -> None:
    _LOADERS[extension.lower()] = loader_cls

def get_loader(file: Path) -> Loader:
    extension = file.suffix.lower()
    try:
        loader_cls = _LOADERS[extension]
    except KeyError as exc:
        raise ValueError(f"No loader registered for extension '{extension}'") from exc
    return loader_cls()

from app.loaders.pdf import PdfLoader  # registro al importar el módulo
register_loader(".pdf", PdfLoader)
```

Sin `register_chunker`/`register_embedder`/`register_vectorstore`/`register_provider`
todavía — no existen esas implementaciones; añadir esos slots ahora sería
especulativo. `registry.py` no importa `pypdf` directamente, solo la clase
`PdfLoader` — el import de `pypdf` queda confinado a `loaders/pdf.py`.

### 4. `backend/app/loaders/pdf.py`

```python
class PdfLoader(Loader):
    def load(self, file: Path) -> list[Page]:
        try:
            reader = pypdf.PdfReader(file)
        except Exception as exc:
            raise LoaderError(f"Could not open PDF '{file.name}': {exc}") from exc

        if len(reader.pages) == 0:
            raise LoaderError(f"PDF '{file.name}' has no pages")

        pages: list[Page] = []
        for index, pdf_page in enumerate(reader.pages, start=1):
            text = (pdf_page.extract_text() or "").strip()
            if text:
                pages.append(Page(text=text, file_name=file.name, page_number=index))

        if not pages:
            raise LoaderError(f"No extractable text found in PDF '{file.name}'")
        return pages
```

- Cualquier excepción de `pypdf` se re-lanza como `LoaderError`: el llamador
  nunca ve un tipo de excepción específico del SDK.
- Una página individual sin texto (p. ej. escaneada) se descarta, pero solo
  se lanza error si **todas** quedan vacías — cumple "nunca lista vacía en
  silencio" sin penalizar un PDF con alguna página de imagen.
- `file_name` guarda solo el nombre, no la ruta local completa (no filtrar
  la estructura de ficheros local en metadatos de citación futuros).
- `page_number` es 1-based (así se mostrará al usuario: "página 3").

`backend/app/loaders/__init__.py` vacío.

### 5. Test y fixture

**Ubicación:** `backend/tests/loaders/test_pdf.py` (con
`backend/tests/__init__.py` y `backend/tests/loaders/__init__.py`), no
`backend/tests/test_pdf.py` plano — la skill `nuevo-proveedor-llm` ya fija
la convención de subcarpeta por componente (`backend/tests/providers/`);
empezar con esa misma convención desde el primer test evita migrar después.

**Fixture: `backend/tests/fixtures/sample.pdf`, fichero binario commiteado**,
no generado en tiempo de test. Alternativa descartada: generar con
`reportlab` (dependencia nueva que el SDD no pide) o con la API de bajo
nivel de `pypdf` (frágil, reimplementa un escritor de PDF). En su lugar,
se construyó el PDF mínimo a mano (bytes PDF 1.4 válidos, sin librerías:
tabla xref, dos páginas, fuente estándar Helvetica sin embeber, operadores
`Tj` con texto ASCII fijo) — determinista, sin red, sin dependencias nuevas.
Contenido: página 1 = `"Hola, este es un documento de prueba."`, página 2 =
`"Segunda pagina con mas texto."`.

```python
FIXTURE = Path(__file__).parent.parent / "fixtures" / "sample.pdf"

def test_load_returns_text_and_page_metadata():
    pages = PdfLoader().load(FIXTURE)
    assert len(pages) == 2
    assert pages[0].page_number == 1
    assert "prueba" in pages[0].text.lower()
    assert pages[1].page_number == 2
    assert pages[0].file_name == "sample.pdf"

def test_registry_resolves_pdf_extension():
    assert isinstance(get_loader(FIXTURE), PdfLoader)

def test_load_raises_on_empty_or_unextractable_pdf(tmp_path):
    # pypdf.PdfWriter().add_blank_page(...) -> página sin content stream,
    # extract_text() siempre vacío; no requiere reportlab ni segunda fixture.
    empty_pdf = tmp_path / "blank.pdf"
    writer = pypdf.PdfWriter()
    writer.add_blank_page(width=200, height=200)
    with open(empty_pdf, "wb") as f:
        writer.write(f)

    with pytest.raises(LoaderError):
        PdfLoader().load(empty_pdf)
```

### 6. Scaffolding de paquetes

`__init__.py` vacío añadido en: `backend/app/core/__init__.py`,
`backend/app/core/interfaces/__init__.py`, `backend/app/loaders/__init__.py`,
`backend/app/schemas/__init__.py`, `backend/tests/__init__.py`,
`backend/tests/loaders/__init__.py`.

## Matices abiertos (no se resuelven en este bloque, a propósito)

1. **Cinco interfaces, una sola implementación.** Justificado porque la
   tabla 5.3 del SDD especifica exactamente estos cinco puntos de extensión
   como contrato del MVP — está especificado, no es especulativo. Es
   posible que `Chunk` (añadir `id`/`document_id`) o el `search` de
   `VectorStore` (pasar de `tuple[Chunk, float]` a un modelo `SearchResult`)
   necesiten crecer cuando se implementen el chunker/vector store reales —
   no es señal de que la interfaz esté mal diseñada ahora.
2. **Dónde se generan `id`/`document_id` de los chunks** queda abierto hasta
   que exista el chunker o `stores/chroma.py`.

## Verificación

```bash
cd backend
../.venv/Scripts/python.exe -m pytest tests/loaders/test_pdf.py -v
```

Las tres pruebas deben pasar: metadatos correctos (texto + página), registro
por extensión resuelve `PdfLoader`, y `LoaderError` se lanza ante un PDF sin
texto extraíble.

### Archivos críticos
- `backend/app/schemas/ingestion.py`
- `backend/app/schemas/llm.py`
- `backend/app/core/interfaces/loader.py`
- `backend/app/core/interfaces/chunker.py`
- `backend/app/core/interfaces/embedder.py`
- `backend/app/core/interfaces/vectorstore.py`
- `backend/app/core/interfaces/llm.py`
- `backend/app/core/registry.py`
- `backend/app/loaders/pdf.py`
- `backend/tests/loaders/test_pdf.py`
- `backend/tests/fixtures/sample.pdf`
