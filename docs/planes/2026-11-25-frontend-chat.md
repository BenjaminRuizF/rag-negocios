# Frontend: chat con citas y transparencia (React + TS + Vite)

- **Fecha de aprobación:** 2026-11-25
- **Commit:** (pendiente)

## Contexto

Primer bloque de frontend (SDD 11). Hoy es 25 de noviembre, entrega el
30: quedan 5 días y aún faltan evaluación, experimentación y el tercer
negocio. Por eso reduzco este bloque a lo que SDD 11 llama "Chat" +
"Citas" + "Transparencia" + "Selector" de workspace — la parte que
demuestra el RAG funcionando de verdad en un navegador. **No** incluyo
"Administración" (crear espacios, subir/borrar documentos): esos
endpoints de API tampoco existen todavía (quedaron pendientes en el
bloque anterior), así que construir esa UI ahora sería contra una API
que no existe.

`node`/`npm` ya están disponibles (v24/v11). `frontend/` existe vacío,
tal como prevé la estructura del SDD
(`src/components/{Chat,Sources,Admin}/`, `src/services/`).

### Decisiones de diseño

1. **Sin cliente SSE nativo (`EventSource`).** `EventSource` del
   navegador solo hace `GET`, y nuestro endpoint es `POST
   /workspaces/{id}/chat` con cuerpo JSON. Se consume con `fetch` +
   `ReadableStream`, parseando a mano los bloques `event:`/`data:`
   (mismo formato que ya parseé en los tests de Python) — sin añadir
   una librería nueva solo para esto.
2. **CORS en el backend, necesario ahora que hay frontend.** `main.py`
   no tenía `CORSMiddleware` (el `revisor-aislamiento` ya señaló que
   era la postura correcta sin frontend). Ahora se añade, permitiendo
   solo el origen del servidor de desarrollo de Vite
   (`http://localhost:5173`).
3. **Selector de workspace, sin `GET /workspaces`.** Ese endpoint no
   existe (pendiente del bloque de administración). La lista de
   workspaces del selector es una constante en el frontend
   (`gimnasio-demo`, `academia-demo`).
4. **Sin tests automáticos de frontend en este bloque.** Verifico con el
   navegador real en vez de montar Vitest/Testing Library ahora.
5. **Sin librería de estilos ni gestor de estado.** CSS plano, `useState`.

## Diseño

### Scaffold

```bash
cd frontend
npm create vite@latest . -- --template react-ts
npm install
```

### `frontend/src/services/types.ts`

Tipos para los eventos SSE y la config, en espejo del backend.

### `frontend/src/services/api.ts`

`streamChat(workspaceId, pregunta)` como generador asíncrono: `fetch` +
`ReadableStream`, parseo manual de bloques `event:`/`data:`.

### Componentes

- `components/Chat/ChatView.tsx`: conversación, input, selector de
  workspace, estados `idle`/`loading`/`error`, streaming en vivo de
  tokens, manejo de `sources`/`metrics`/`result`/`error`.
- `components/Sources/SourcesPanel.tsx`: citas expandibles con fichero,
  página/apartado y texto del fragmento.
- Transparencia: proveedor, modelo y latencia por respuesta.

### Backend: CORS

`backend/app/main.py` — `CORSMiddleware` permitiendo solo
`http://localhost:5173`.

## Verificación

Backend real (`uvicorn`) + `npm run dev`, probado a mano en el
navegador: pregunta con respaldo (con citas), cambio de workspace sin
fuga visual, pregunta sin respaldo (sin_informacion), backend caído a
mitad de pregunta (error controlado).

### Archivos críticos
- `frontend/` (scaffold de Vite)
- `frontend/src/services/types.ts`
- `frontend/src/services/api.ts`
- `frontend/src/components/Chat/ChatView.tsx`
- `frontend/src/components/Sources/SourcesPanel.tsx`
- `backend/app/main.py` (CORS)
