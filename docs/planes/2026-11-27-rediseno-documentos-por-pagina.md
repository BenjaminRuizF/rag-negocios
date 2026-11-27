# Rediseño visual y previsualización de documentos

- **Fecha de aprobación:** 2026-11-27
- **Rama:** `feature/acceso-por-negocio` (no toca `master`, que conserva la
  versión evaluada intacta).

## Contexto

Trabajo puramente de interfaz sobre la rama de acceso por negocio, pedido
directamente: rediseño visual del login y separación de la vista del
negocio en dos pantallas (chat / documentos), con previsualización de los
documentos subidos. No afecta al núcleo evaluado (`master`).

## Diseño

**Backend.** Un endpoint nuevo para servir el contenido crudo de un
documento, protegido con la misma clave de acceso que ya usan el resto de
rutas del workspace:

```
GET /workspaces/{workspace_id}/documents/{document_id}/contenido
```

Busca el registro en SQLite (404 si no existe), sirve el fichero desde
`workspace_docs_dir` con el `Content-Type` correspondiente a su
extensión. No reimplementa nada del pipeline de ingesta ni toca Chroma.

**Frontend.**
- Vista del negocio con dos pestañas (estado local, sin añadir
  `react-router`): "Chat" y "Documentos".
- `DocumentosPanel`: además de subir/listar/borrar, un botón "Ver" por
  documento que previsualiza su contenido:
  - PDF: `<iframe>` con una URL de blob.
  - TXT/MD: texto plano en un `<pre>`.
  - DOCX: conversión a HTML en el cliente con `docx-preview` (nueva
    dependencia, ~50 KB) — el navegador no lo renderiza nativamente.
- `EntradaView` y estilos generales: rediseño visual (tarjeta centrada,
  tipografía y color más cuidados, espaciado) solo con CSS propio, sin
  librería de componentes.

## Verificación

- Tests backend: el endpoint de contenido (200 con el tipo correcto,
  404 si no existe el documento, 401 sin clave o con la de otro
  workspace).
- `revisor-aislamiento` tras el cambio en `api/documents.py`.
- `pytest` completo y `tsc --noEmit`.
- Prueba manual en el navegador: subir un PDF, un DOCX y un TXT/MD y
  previsualizar cada uno.

## Revisión (`revisor-aislamiento`)

Sin hallazgos de aislamiento, path traversal ni fuga de claves en el
endpoint de contenido: `require_workspace_access` bloquea claves ajenas
igual que en el resto de rutas, `get_document` filtra por
`workspace_id`, y `record.nombre` ya viene saneado desde la subida
(`_nombre_seguro`), así que no hay forma de servir un fichero fuera de
`workspace_docs_dir`.

Un hallazgo real de severidad baja, corregido: `FileResponse` con
`filename` usa por defecto `Content-Disposition: attachment`, que
fuerza la descarga en vez de la previsualización. No se notó en la
prueba manual porque el frontend consume el contenido vía `fetch` +
blob (indiferente a esa cabecera), pero rompería una previsualización
que enlazara directamente a la URL. Corregido con
`content_disposition_type="inline"` y fijado con un test.

Sin cambios (nit, informativo): falta la cabecera
`X-Content-Type-Options: nosniff`. Bajo riesgo porque el `Content-Type`
ya es explícito por extensión; se deja documentado para si en el futuro
el documento pudiera venir de un tercero no confiable.

### Archivos críticos
- `backend/app/api/documents.py`
- `frontend/src/components/Documentos/DocumentosPanel.tsx`
- `frontend/src/components/Acceso/EntradaView.tsx`
- `frontend/src/components/Chat/ChatView.tsx`
- `frontend/src/App.css`
- `frontend/src/services/api.ts`

## Commit

`04aa4a6` — Servir el contenido de un documento para previsualizarlo
