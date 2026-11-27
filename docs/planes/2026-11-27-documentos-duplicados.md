# Rechazar documentos ya indexados en la subida

- **Fecha de aprobación:** 2026-11-27
- **Rama:** `feature/acceso-por-negocio`.
- **Commit:** `be1cf42` — Chat con pestanas en la cabecera y rechazo de documentos duplicados

## Contexto

El autor subió `EU_SBTL8000_Datasheet_20251229 (1).pdf` (el "(1)" lo añade
el navegador al descargar dos veces) a un negocio que ya tenía
`EU_SBTL8000_Datasheet_20251229.pdf`. Como el id del documento se deriva
del nombre de fichero, el sistema lo trató como un documento nuevo y
**indexó el mismo contenido por segunda vez** (fragmentos duplicados en
el índice). Si se sube el mismo fichero con el mismo nombre, la ingesta
ya no reindexa (compara el hash), pero la API respondía "Indexado" como
si fuera nuevo.

| Caso | Antes | Ahora |
|---|---|---|
| Mismo nombre y mismo contenido | No reindexa, pero responde 201 "Indexado" | 409: ya está indexado |
| Otro nombre y mismo contenido | Indexa otra vez (duplica fragmentos) | 409: ya está indexado como `<nombre existente>`; no se guarda ni se indexa nada |
| Mismo nombre y contenido distinto | Reindexa (sustituye) | Igual |

## Diseño

- `services/documents.py`: `find_indexed_document_by_hash(conn, workspace_id, hash)`,
  filtrada por workspace (dos negocios pueden tener el mismo fichero sin
  interferir).
- `POST /workspaces/{id}/documents`: calcula el SHA-256 del contenido
  subido (el mismo que guarda la ingesta) **antes** de escribir el
  fichero; si ya existe en ese negocio un documento indexado con ese
  hash, responde 409 con un mensaje que nombra el fichero existente y no
  toca disco, SQLite ni Chroma.
- Frontend (`SubirDocumentos.tsx`): estado "Ya indexado" en rojo con el
  mensaje del backend, en vez de "✓ Indexado".
- Fuera de alcance: limpiar el duplicado que ya existe (se borra desde
  la pestaña Documentos).

## Verificación

Tests de API para los tres casos (incluido que un 409 no escribe el
fichero ni cambia la base de datos, y que el mismo contenido en otro
negocio sí se acepta); suite completa; `revisor-aislamiento`.

## Resultado

- Suite: 207 tests en verde (4 nuevos: mismo fichero dos veces, mismo
  contenido con otro nombre sin efectos secundarios, mismo nombre con
  contenido nuevo, mismo contenido en otro negocio). Build y lint del
  frontend sin errores.
- `revisor-aislamiento`: sin hallazgos bloqueantes. La búsqueda por hash
  está filtrada por workspace; el 409 solo nombra documentos del propio
  negocio (que el cliente ya ve con `GET /documents`); el rechazo ocurre
  antes de escribir en disco, SQLite o Chroma.
- Limitaciones anotadas, sin cambios: no hay límite de tamaño de subida
  (ya ocurría antes); dos subidas simultáneas del mismo contenido con
  nombres distintos podrían pasar ambas la comprobación (carrera, solo
  afecta al índice del propio negocio); si la ingesta de un fichero con
  el mismo nombre y contenido nuevo falla, el fichero nuevo queda en
  disco (ya ocurría antes).
- El duplicado que ya existía en `academia-demo` no se limpia aquí: se
  borra desde la pestaña Documentos.

## Ampliación: mismo nombre en otro formato (opción B, aprobada)

El id del documento es el nombre sin extensión (misma convención que
`ingest.py`), así que subir `hola.txt` con `hola.pdf` ya indexado
sustituía la fila y los fragmentos del PDF y dejaba su fichero huérfano
en disco. Se valoraron dos opciones:

- **A.** Usar el nombre completo con extensión como id: permite que
  convivan, pero cambia la convención en la ingesta (núcleo) y en
  `ingest.py`, y obliga a reconstruir el índice. Descartada a tres días
  de la entrega; queda como mejora futura.
- **B (elegida).** Rechazar la subida con 409 si ya existe en el negocio
  un documento con el mismo id y distinto nombre de fichero: "Ya existe
  «hola.pdf» con el mismo nombre. Bórralo o renombra el nuevo fichero
  antes de subirlo." Mismo nombre y misma extensión sigue siendo una
  nueva versión (reindexa).

El 409 pasa a llevar `detail = {"codigo", "mensaje"}` con `codigo`
`duplicado` o `nombre_en_uso`, para que el frontend muestre "Ya indexado"
o "Nombre en uso" en rojo. Test nuevo: el original se conserva (fila,
fichero y fragmentos) y el nuevo no se escribe.

Revisión (`revisor-aislamiento`): sin hallazgos bloqueantes; las dos
comprobaciones filtran por el workspace de la ruta y nada se escribe
antes de los rechazos. Aplicada su observación sobre mayúsculas: en
Windows `Hola.md` y `hola.md` son el mismo fichero en disco, pero sus
ids eran distintos, así que el nuevo sobrescribía el fichero del
anterior. La comparación del id ignora ahora mayúsculas
(`find_document_by_id_ignoring_case`), con su test. Suite: 209 en verde.

### Archivos críticos
- `backend/app/services/documents.py`
- `backend/app/api/documents.py`
- `backend/tests/api/test_documents.py`
- `frontend/src/components/Documentos/SubirDocumentos.tsx`, `frontend/src/services/api.ts`
