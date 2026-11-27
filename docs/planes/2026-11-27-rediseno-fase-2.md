# Rediseño visual, fase 2: solo lo de complejidad baja

- **Fecha de aprobación:** 2026-11-27
- **Rama:** `feature/acceso-por-negocio` (no toca `master`).
- **Pendiente: revisión visual del autor.** Verificado en el navegador
  por el asistente (contra las maquetas y con datos reales), pero el
  usuario todavía no lo ha mirado en persona. Revisar antes de dar esta
  fase por cerrada.

## Contexto

A partir de las maquetas que propuso el usuario, se explicó el coste de
cada pieza (ver conversación) y se decidió implementar todo lo de
complejidad baja/baja-media, dejando explícitamente para más adelante:

- El resaltado de la frase exacta dentro del fragmento (solo se muestra
  el fragmento completo, como ya hacía `SourcesPanel`).

Dos piezas de complejidad media que no se pidieron explícitamente
tampoco se implementan aquí, y se simplifican así:

- Preguntas sugeridas en el estado vacío del chat: genéricas y fijas en
  el frontend, no por negocio (evita tocar `config.yaml`/el contrato de
  `GET /workspaces/{id}/config`).
- Barra de zoom/página unificada en la previsualización: se mantiene el
  visor nativo de cada formato (el PDF ya trae su propia barra con zoom
  y descarga gratis desde el navegador).

## Diseño

**Paleta y marca.** Nuevos tokens en `App.css` (azul marino + dorado),
un icono de marca inline (SVG), insignias de color por formato
(PDF/DOCX/MD/TXT) en la tabla de documentos.

**Acceso y administración** (`EntradaView.tsx`, `AdminView.tsx`): layout
de dos columnas (panel azul marino decorativo + formulario en blanco).
Añadido: botón "Mostrar/Ocultar" en el campo de clave; vista previa en
vivo de "así aparecerá" al crear un negocio (ya teníamos el estado, solo
le falta el render).

**Chat** (`ChatView.tsx`, `SourcesPanel.tsx`): estado vacío con
cabecera, nº de documentos del negocio y preguntas de ejemplo
(genéricas, al pulsar una se envía directamente). Botón "Nueva
conversación" (vacía el historial). Las citas pasan a numerarse de
forma secuencial (1, 2, 3...) en vez de mostrar el id interno del
fragmento, y en vez de desplegarse bajo cada respuesta abren un panel
fijo a la derecha con el fragmento completo y un enlace "Abrir
documento" que cambia a la pestaña Documentos y abre ese fichero.

**Documentos** (`DocumentosPanel.tsx` se divide en tres componentes):
- `TablaDocumentos.tsx`: tabla con filtro por formato (Todos/PDF/DOCX/MD/TXT,
  cliente, sobre la lista ya cargada) e insignia de color por extensión.
- `DocumentoPreview.tsx` (adaptado): dentro de una vista maestro-detalle
  (lista de ficheros a la izquierda, visor a la derecha) en vez de un
  modal; cabecera con nombre + "Descargar" (mismo blob que ya se carga
  para previsualizar).
- `SubirDocumentos.tsx` (nuevo): arrastrar y soltar + selección
  múltiple; validación de formato en cliente antes de subir (aviso en
  rojo + "Quitar", sin llamar al backend); progreso real de subida por
  fichero vía `XMLHttpRequest` (no `fetch`, que no expone
  `upload.onprogress`); al terminar la subida se muestra "Indexando..."
  hasta que llega la respuesta del servidor.
- `DocumentosPanel.tsx` pasa a ser el contenedor que alterna entre las
  tres vistas y mantiene la lista cargada una sola vez.

**Sin cambios en el backend** en este bloque: todo lo anterior se apoya
en endpoints ya existentes.

## Verificación

- `tsc --noEmit` y `pytest` (el backend no cambia, pero se confirma que
  sigue en verde).
- Prueba manual en el navegador con un workspace de prueba: estado
  vacío, pregunta de ejemplo, citas numeradas y panel de fuente, "Abrir
  documento", tabla con filtros, previsualización maestro-detalle,
  subida con arrastrar y soltar y progreso real, fichero rechazado por
  formato.

### Archivos críticos
- `frontend/src/App.css`, `frontend/src/App.tsx`
- `frontend/src/components/Acceso/EntradaView.tsx`
- `frontend/src/components/Admin/AdminView.tsx`
- `frontend/src/components/Chat/ChatView.tsx`
- `frontend/src/components/Sources/SourcesPanel.tsx`
- `frontend/src/components/Documentos/{DocumentosPanel,TablaDocumentos,DocumentoPreview,SubirDocumentos}.tsx`
- `frontend/src/services/api.ts`

## Commit

`c5c4779` — Rediseno visual fase 2: paleta, dos columnas, panel de fuente y tabla de documentos
