# Lector DOCX: extraer también las tablas

- **Fecha de aprobación:** 2026-11-25
- **Commit:** `436ec66` — Lector DOCX: extraer tambien las tablas, en orden de aparicion

## Contexto

Incidencia 3 de la prueba de apertura (`docs/apertura.md`): `DocxLoader`
solo recorría `document.paragraphs`, así que el contenido de las tablas
se perdía sin error ni aviso. En `fisioterapia-demo` una sección de
`condiciones.docx` que era solo una tabla desapareció del texto
extraído; se esquivó convirtiendo la tabla en párrafo. SDD 3.2 deja
fuera la "extracción avanzada de tablas", pero una tabla simple en DOCX
es un caso básico, y perder contenido en silencio va contra la regla de
la skill `nuevo-lector` ("nunca devuelvas una lista vacía en silencio").

## Diseño

- `DocxLoader` recorre los hijos del cuerpo del documento en orden de
  aparición (párrafos `w:p` y tablas `w:tbl`), en vez de solo los
  párrafos.
- Cada fila de una tabla se convierte en una línea con las celdas
  separadas por ` | `; las celdas combinadas (que python-docx repite) no
  se duplican y las filas vacías se omiten. La tabla entera es un
  bloque de texto dentro del apartado del encabezado anterior, igual que
  un párrafo.
- La detección de encabezados y de documentos vacíos no cambia.
- DOCX sin tablas: salida idéntica a la actual (se comprueba con los 5
  DOCX de los workspaces), así que no hace falta reindexar nada.
- No se cambian los documentos de `fisioterapia-demo` ya evaluados.

## Verificación

Fixture nuevo `backend/tests/fixtures/sample_tabla.docx` con párrafo,
tabla (con celda combinada) y párrafo; tests de texto, orden, apartado y
celdas combinadas; suite completa.

### Archivos críticos
- `backend/app/loaders/docx.py`
- `backend/tests/loaders/test_docx.py`
- `backend/tests/fixtures/sample_tabla.docx`
