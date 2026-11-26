# Crear negocios y subir/borrar documentos por API

- **Fecha de aprobación:** 2026-11-26

## Contexto

El objetivo explícito era que alguien pueda probar el sistema de verdad:
meter sus propios ficheros, que se indexen, y preguntar — sin que el
autor del TFM tenga que ejecutar un script a mano. Eso es justo RF2 y los
criterios de aceptación #1-2 del SDD (sección 10, tabla de la API;
sección 19), pendientes desde el bloque de backend (`CLAUDE.md`, "Estado
actual"): hasta ahora solo existía `GET /workspaces/{id}/documents`; la
ingesta se hacía con `backend/scripts/ingest.py`.

## Diseño

1. **`POST /workspaces/{id}/documents`** y **`DELETE
   /workspaces/{id}/documents/{document_id}`**: exponen por HTTP el
   pipeline y el borrado que ya existían y estaban probados
   (`ingest_document` en `rag/ingestion.py`, `vector_store.delete`), sin
   reimplementarlos. El nombre de fichero subido se sanea con
   `Path(...).name` (descarta cualquier componente de ruta) antes de
   guardarlo en `workspaces/{id}/docs/`; `ingest_document` corre en un
   hilo aparte (`asyncio.to_thread`) para no bloquear el event loop,
   igual que ya hace `chat.py` con `run_chat`.
2. **`POST /workspaces`**: crea `config.yaml` con los mismos valores por
   defecto que ya usan los tres workspaces existentes
   (`modelo`/`embeddings` tomados de `Settings`, `recuperacion` por
   defecto, mismo `mensaje_sin_respuesta`) y un `docs/` vacío. Nueva
   función `create_workspace_config` en `core/config.py`, nueva excepción
   `WorkspaceAlreadyExistsError` (409).
3. **Deliberadamente fuera de alcance** (por tiempo, con 4 días hasta la
   entrega): editar la configuración de un workspace ya creado. Crear
   más que suficiente para que "suban ficheros y pregunten" funcione de
   verdad; editar `config.yaml` a mano sigue disponible como hasta ahora.
4. **Frontend**: un panel mínimo (`AdminPanel.tsx`) junto al selector de
   negocio — formulario para crear workspace, botón de subir fichero,
   lista de documentos con su estado y botón de borrar. Sin diseño
   elaborado a propósito (prioridad 1 de `CLAUDE.md`: un RAG fiable antes
   que una interfaz vistosa).

## Revisión de aislamiento (`revisor-aislamiento`)

Sin hallazgos que crucen workspaces ni expongan secretos. `workspace_id`
se valida siempre contra el regex canónico y la existencia real antes de
tocar filesystem/Chroma/SQLite; el borrado usa el `nombre` ya guardado en
BD (no el `document_id` crudo de la URL) para localizar el fichero;
Chroma aísla por colección, no solo por filtro.

4 hallazgos de severidad baja, ninguno de aislamiento:

1. **Corregido aquí:** condición de carrera entre comprobar que el
   workspace no existe y crear su carpeta — dos `POST /workspaces`
   simultáneos con el mismo id podían dar un 500 en vez de un 409.
   `create_workspace_config` ahora captura `FileExistsError` del `mkdir`.
2. **Limitación conocida, no corregida:** el regex del id de workspace
   acepta nombres reservados de Windows (`con`, `nul`, `aux`, `com1`...),
   que podrían comportarse mal como carpeta en el entorno de desarrollo
   actual (win32). Caso límite, no una fuga de datos.
3. **Limitación conocida, no corregida:** dentro de un mismo workspace,
   el `document_id` se deriva del nombre de fichero sin extensión
   (`destination.stem`, misma convención que `ingest_workspace` ya
   usaba). Subir `faq.md` y luego `faq.pdf` comparte `document_id="faq"`:
   la fila de BD y los vectores reflejan solo el último, y el fichero
   anterior queda huérfano en `docs/`, invisible para la API. Cambiar el
   esquema de id solo para la subida por API crearía una inconsistencia
   con el script de ingesta; se deja documentado en vez de tocar una
   convención compartida y ya probada bajo presión de tiempo.
4. **Limitación conocida, no corregida:** en el borrado, si el `unlink`
   final del fichero fallara por algo distinto de "no existe" (p. ej.
   permisos) después de ya borrar BD y vectores, quedaría un fichero
   huérfano en disco. Caso de borde de baja probabilidad.

## Verificación

- `pytest` completo: 178 tests en verde (15 nuevos: creación de
  workspace con id inválido/duplicado, subida con formato no admitido,
  subida con nombre de fichero con path traversal, borrado con workspace
  o documento inexistente, etc.).
- Prueba manual de extremo a extremo en el navegador: crear un negocio
  nuevo, subir un documento real, verlo "Indexado", preguntar sobre su
  contenido (respuesta correcta citando la fuente, llamada real a
  Gemini), borrarlo y comprobar que desaparece de la lista, del disco y
  de Chroma.

### Archivos críticos
- `backend/app/core/config.py`
- `backend/app/api/workspaces.py`
- `backend/app/api/documents.py`
- `backend/app/main.py`
- `frontend/src/components/Admin/AdminPanel.tsx`
- `frontend/src/services/api.ts`
- `frontend/src/services/types.ts`

## Commit

`f8d30c2` — Permitir crear negocios y subir/borrar documentos por API
