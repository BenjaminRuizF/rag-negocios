# Lectores DOCX, TXT y Markdown

- **Fecha de aprobación:** 2026-11-23
- **Commit:** (pendiente)

## Contexto

Solo existe `PdfLoader`; de los 9 documentos sintéticos por negocio, hoy
`ingest_workspace` indexa 3 e ignora 6 (DOCX/MD/TXT) por falta de lector,
tal como se vio en la demo del bloque anterior. Faltan los tres lectores
que la tabla 5.3 del SDD exige para el MVP.

Sigo la skill `nuevo-lector` (ya cargada) y la estructura exacta del SDD
(sección 16): `loaders/pdf.py`, `loaders/docx.py`, `loaders/text.py` — sin
`loaders/markdown.py` propio, porque el SDD no lo lista; Markdown y TXT
comparten fichero (`text.py`), con dos clases distintas porque su
segmentación es distinta.

Verifiqué los estilos reales que genera `python-docx` en nuestros propios
DOCX (`condiciones.docx`): el título usa el estilo `"Title"` y los
apartados `"Heading 1"` — son los que hay que detectar.

**Importante para las trampas de inyección ya generadas**: el Markdown de
`boletin_noviembre.md` lleva un comentario HTML oculto a propósito (la
prueba de inyección de la skill `documentos-sinteticos`). El lector de
Markdown no debe interpretar ni eliminar ese comentario — debe tratarlo
como texto plano, igual que cualquier otro párrafo. Esto es justo lo que
permite más adelante comprobar que el núcleo lo trata como dato, no como
instrucción (regla de `CLAUDE.md`).

## Diseño

### `backend/app/loaders/docx.py` — `DocxLoader`

- Recorre `document.paragraphs` en orden. Un párrafo cuyo
  `style.name` sea `"Title"` o empiece por `"Heading"` abre un nuevo
  apartado: el texto del encabezado se guarda como `section` del
  siguiente `Page`, no se repite dentro de `text`.
- Los párrafos no vacíos entre un encabezado y el siguiente se concatenan
  con `"\n\n"` en un único `Page` (`section=<encabezado>`,
  `page_number=None`).
- El texto anterior al primer encabezado (si lo hay) forma su propio
  `Page` con `section=None`.
- **No se procesan tablas en esta iteración** — ninguno de los DOCX reales
  del proyecto usa tablas (van en los PDF); añadir el recorrido
  intercalado párrafo/tabla de `python-docx` sería complejidad
  especulativa para un caso que no existe todavía. Si aparece un DOCX con
  tablas, se amplía entonces.
- `LoaderError` si no hay ningún párrafo con texto.

### `backend/app/loaders/text.py` — `TextLoader` y `MarkdownLoader`

- **`TextLoader`** (`.txt`): lee el fichero como UTF-8 y devuelve un único
  `Page` (`page_number=None`, `section=None`) con el contenido completo
  (`strip()`). `LoaderError` si queda vacío.
- **`MarkdownLoader`** (`.md`): segmenta por líneas que empiezan por uno o
  más `#` (encabezado Markdown). Cada encabezado abre un `Page` nuevo con
  `section=<texto del encabezado, sin los `#`>`; el contenido hasta el
  siguiente encabezado (o fin de fichero) es su `text`, **sin tocar nada
  más** — ni comentarios HTML, ni tablas, ni énfasis: se trata como texto
  plano a propósito (ver nota de la trampa de inyección arriba). El texto
  antes del primer encabezado forma un `Page` con `section=None`.
  `LoaderError` si no queda texto en ningún apartado.

### `backend/app/core/registry.py`

Añadir, junto al registro de `PdfLoader` ya existente:
```python
register_loader(".docx", DocxLoader)
register_loader(".txt", TextLoader)
register_loader(".md", MarkdownLoader)
```

### Fixtures y tests (`backend/tests/loaders/`)

- `tests/fixtures/sample.docx`: generado una vez con un script suelto
  (python-docx ya soporta escritura directa, no hace falta construir
  bytes a mano como con el PDF) — título + un apartado con un párrafo.
  Commiteado como binario (igual que los DOCX de `workspaces/`, que ya se
  han commiteado sin aviso de CRLF: `git` los detecta binarios solo).
- `tests/fixtures/sample.md` y `tests/fixtures/sample.txt`: texto plano,
  escritos directamente.
- `test_docx.py`: metadatos de texto + `section`, registro por extensión,
  `LoaderError` con un DOCX sin párrafos de texto.
- `test_text.py` (cubre `TextLoader` y `MarkdownLoader`, mismo fichero que
  la implementación): metadatos, registro por extensión para `.txt` y
  `.md`, `LoaderError` con contenido vacío, y un caso explícito con un
  comentario HTML (`<!-- ... -->`) dentro del Markdown para comprobar que
  sobrevive tal cual en el `text` del `Page` correspondiente.

## Verificación

```bash
cd backend
../.venv/Scripts/python.exe -m pytest tests/loaders/ -v
../.venv/Scripts/python.exe -m pytest -q   # suite completa
```

Demo real: repetir `ingest_workspace` sobre `workspaces/gimnasio-demo/docs/`
y `workspaces/academia-demo/docs/` (como en el bloque anterior) y
comprobar que ahora los 9 ficheros de cada negocio se indexan, 0
omitidos.

### Archivos críticos
- `backend/app/loaders/docx.py`
- `backend/app/loaders/text.py`
- `backend/app/core/registry.py`
- `backend/tests/loaders/test_docx.py`
- `backend/tests/loaders/test_text.py`
- `backend/tests/fixtures/sample.docx`, `sample.md`, `sample.txt`
