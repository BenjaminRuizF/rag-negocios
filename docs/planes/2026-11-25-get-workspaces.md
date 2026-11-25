# `GET /workspaces` y selector del frontend desde la API

- **Fecha de aprobación:** 2026-11-25
- **Commit:** `4bc813b` — GET /workspaces y selector del frontend cargado desde la API

## Contexto

RF1 (crear y listar espacios) y SDD 10 incluyen `GET /workspaces`, que
no existía. Por eso el selector del frontend era una lista fija y la
prueba de apertura obligó a editarlo (incidencia 1 de
`docs/apertura.md`).

## Diseño

- **Backend:** `GET /workspaces` → `[{"id": "...", "nombre": "..."}]`,
  ordenado por id, a partir de las carpetas con `config.yaml` (misma
  validación que el resto de la API). Un `config.yaml` inválido se omite
  y se registra un aviso con su id (sin contenido), para no dejar sin
  selector a los demás negocios.
- **Campo opcional `nombre` en `config.yaml`** (texto visible; por
  defecto, el id). El ejemplo de SDD 6 no lo tiene, pero SDD 8.1 define
  el workspace como "ID, nombre, ruta de configuración" y
  `sync_workspace` ya preveía este campo. Se añade a los tres
  workspaces; `ingest.py` lo guarda en la tabla `workspaces`.
- **Frontend:** el selector se carga desde `GET /workspaces` al
  arrancar, con estados de carga y de error (envío desactivado si no hay
  lista).
- **Seguridad:** sin autenticación, como el resto de la API del MVP:
  cualquier cliente ve ids y nombres de los negocios, nunca sus
  documentos (RNF1 trata del aislamiento documental).

## Fuera de alcance

- `POST /workspaces` (crear un negocio escribiendo `config.yaml` desde el
  servidor).
- Lista fija de `eval/run_eval.py` (incidencia 2 de la apertura).

## Verificación

Tests de API (lista real, orden, nombre por defecto, config inválido
omitido) y de `sync_workspace`; suite completa; `revisor-aislamiento`;
comprobación en el navegador.

## Resultado

- Suite: 155 tests en verde (6 nuevos). Build y lint del frontend sin
  errores. En el navegador, el selector carga los tres negocios desde la
  API, sin errores en consola (el estado de error no se probó en el
  navegador: exigía parar el backend del usuario).
- `revisor-aislamiento`: sin hallazgos críticos ni altos. Aplicados los
  cuatro menores: se omiten también configs ilegibles (no UTF-8,
  `OSError`) y los que tienen `workspace:` distinto de su carpeta (el
  pipeline rechazaría todas sus preguntas); el id se registra con `%r`;
  `encodeURIComponent` en la URL del chat.
- La lista queda ordenada por id, así que el negocio por defecto pasa a
  ser `academia-demo`.

### Archivos críticos
- `backend/app/api/workspaces.py`
- `backend/app/core/config.py`
- `backend/app/services/workspaces.py`
- `backend/scripts/ingest.py`
- `frontend/src/services/api.ts`, `frontend/src/components/Chat/ChatView.tsx`
- `workspaces/*/config.yaml`
