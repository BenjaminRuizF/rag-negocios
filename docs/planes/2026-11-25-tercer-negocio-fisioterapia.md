# Tercer negocio y prueba de apertura: clínica de fisioterapia

- **Fecha de aprobación:** 2026-11-25
- **Commit:** `f8685ad` — Tercer negocio (fisioterapia-demo) y prueba de apertura

## Contexto

Criterio de aceptación 9 y experimento 8 del SDD (12.5): incorporar un
tercer negocio solo con configuración y documentos, sin cambios en el
núcleo, registrando tiempo, ficheros añadidos, líneas del núcleo
modificadas e incidencias en `docs/apertura.md`.

**Negocio elegido:** clínica de fisioterapia (decisión del usuario; SDD
18 la dejaba pendiente entre gestoría y fisioterapia). Motivo: el
gimnasio ya tiene la trampa "fisioterapia deportiva, sin precio", así que
la misma pregunta debe abstenerse en `gimnasio-demo` y responder en el
nuevo workspace: la prueba de aislamiento más exigente.

## Estado previo (antes de empezar)

`backend/app/` no contiene referencias a negocios concretos (solo dos
comentarios). Fuera del núcleo hay dos listas fijas que la prueba
pondrá de manifiesto:

- `frontend/src/components/Chat/ChatView.tsx`: selector de workspaces
  constante (no existe `GET /workspaces`).
- `eval/run_eval.py`: `WORKSPACES` y `MARKERS` (marcadores de fuga).

## Diseño

1. Cronómetro desde el primer fichero (inicio: 2026-11-25 21:31:59).
2. `workspaces/fisioterapia-demo/ficha_maestra.md` y 6 documentos (2 PDF,
   1 DOCX, 2 Markdown, 1 TXT) generados con un módulo nuevo en
   `backend/scripts/synthetic_docs/` (fuera del núcleo), con todas las
   trampas obligatorias de la skill `documentos-sinteticos` y conceptos
   compartidos con los otros negocios (alta, cuota mensual, horarios,
   baja) con valores distintos. Solo se genera el nuevo negocio: regenerar
   los otros cambiaría sus ficheros y forzaría su reindexado.
3. `config.yaml` copiado de `gimnasio-demo`.
4. Ingesta con `ingest.py --workspace fisioterapia-demo`; todos
   `INDEXED`; el índice de los otros dos no se toca.
5. API sin cambios de código: pregunta con respuesta, sin respuesta y de
   aislamiento (~3 llamadas).
6. Listas fijas: primero se constata el efecto sin tocarlas; luego se
   añaden las entradas mínimas y se registran como incidencia.
7. 15 preguntas (6 simples, 4 combinadas, 5 sin respuesta; 10 `dev` / 5
   `test`) y 3 cruzadas nuevas. Evaluación de `dev` del nuevo workspace y
   de las cruzadas (~17 llamadas nuevas; el resto sale de la caché).
8. `docs/apertura.md`.

## Resultado

Registrado en `docs/apertura.md`: ~9 minutos, 0 líneas del núcleo, 3
líneas fuera del núcleo (frontend y `run_eval.py`) y una limitación del
lector DOCX (no extrae tablas) esquivada en los datos. Suite: 132 tests
en verde; build del frontend correcto. No se ejecutó
`revisor-aislamiento`: no hay cambios en `stores/`, `rag/` ni `api/`.

### Archivos críticos
- `workspaces/fisioterapia-demo/`
- `backend/scripts/synthetic_docs/fisiovida.py`
- `eval/questions/fisioterapia-demo.json`, `eval/questions/cruzadas.json`
- `docs/apertura.md`
