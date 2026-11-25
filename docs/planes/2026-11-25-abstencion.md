# Abstención en dos capas

- **Fecha de aprobación:** 2026-11-25
- **Commit:** `19ad751` — Abstencion en dos capas: el modelo declara sin_informacion

## Contexto

La auditoría del 25-11 detectó que el sistema nunca devolvía
`sin_informacion` en la práctica: solo ocurría si la búsqueda no
devolvía ningún fragmento, y con `umbral: null` siempre llegan K. Las 12
preguntas sin respuesta de `dev` salieron con estado `ok` (el modelo se
negaba en texto libre) y `run_eval.py` no medía rechazo correcto ni
falso rechazo (RF7, H5, criterio de aceptación 6).

### Calibración del umbral (dev, sin llamadas al LLM)

Distancia coseno al fragmento más cercano, 40 preguntas de `dev`, índice
real (e5-base, fragmentos de 800/100):

| Tipo | n | mín. | mediana | máx. |
|---|---|---|---|---|
| Simples | 18 | 0,100 | 0,156 | 0,187 |
| Combinadas | 10 | 0,106 | 0,149 | 0,164 |
| Sin respuesta | 12 | 0,110 | 0,161 | 0,209 |

Las distribuciones se solapan casi por completo: las preguntas sin
respuesta del dataset se diseñaron sobre temas que sí aparecen en los
documentos (un precio no indicado, un horario no publicado). Un umbral de
0,19 rechazaría 3/12 sin falsos rechazos, pero con un margen de 0,003
sobre la respondible más lejana (0,187): sería sobreajuste a `dev`.

**Decisión:** el umbral se mantiene en `null` y la suficiencia se decide
con una validación adicional del modelo (SDD 8.4: "se probará reranking o
una validación adicional de suficiencia"). Se matiza la regla de
`CLAUDE.md` ("en lugar de llamar al LLM"), que este índice no permite
cumplir solo con la señal vectorial.

## Diseño

1. **Respuesta estructurada** (`schemas/response.py`): campo opcional
   `sin_informacion: bool = False`, compatible con las respuestas
   existentes (SDD 9.3 da el formato como ejemplo recomendado).
2. **Prompt** (`rag/prompting.py`): si los fragmentos no contienen la
   información pedida, el modelo devuelve `sin_informacion: true` y
   `afirmaciones: []`. Una respuesta parcial respaldada sigue siendo
   `false`.
3. **Pipeline** (`rag/pipeline.py`): con `sin_informacion: true` el
   resultado tiene estado `sin_informacion` y el texto es siempre el
   `mensaje_sin_respuesta` del `config.yaml`, nunca el del modelo; se
   descartan las afirmaciones. Se conservan los fragmentos recuperados
   (para el análisis de la evaluación) y el proveedor, modelo y latencia
   de la llamada.
4. **API**: sin cambios; el estado `sin_informacion` ya produce los
   eventos `result` + `done`, que el frontend ya gestiona.
5. **`eval/run_eval.py`**:
   - Rechazo correcto (sin respuesta → `sin_informacion`) y falso rechazo
     (respondible → `sin_informacion`), por tipo y por workspace.
   - Clave de caché = hash de la petición real: mensajes enviados
     (prompt, fragmentos y pregunta), modelo efectivo del `.env` y
     opciones de generación. Un cambio de prompt, de índice o de modelo
     invalida la caché en lugar de devolver respuestas antiguas.
6. **Tests** sin red de esquema, prompt, pipeline, API y clave de caché.

## Fuera de alcance

- Ajustar el prompt para preguntas combinadas (fallo del descuento
  familiar): se medirá aparte para no mezclar efectos.
- Uso del modelo del `config.yaml` en el proveedor.

## Verificación

Suite pytest; `revisor-aislamiento`; reevaluación de `dev` y cruzadas
(~60 llamadas reales) solo tras confirmación explícita.

## Resultado del código

- Suite: 130 tests en verde (116 previos + 14 nuevos).
- La latencia del resumen de `run_eval.py` pasa a incluir también las
  preguntas sin respuesta (antes solo las respondibles): no es
  directamente comparable con `dev_20261125T133725Z.json`.

## Resultado de la evaluación (25-11, ~60 llamadas reales)

`eval/results/dev_20261125T200835Z.json` y
`eval/results/cruzadas_20261125T201027Z.json`, sin errores de proveedor.

| Métrica (dev) | Antes (133725Z) | Ahora |
|---|---|---|
| Rechazo correcto (12 sin respuesta) | 0/12 (no medido; todo `ok`) | **12/12** |
| Falso rechazo (28 respondibles) | 0/28 | **2/28** (7 %) |
| Recall@5 simples / combinadas | 1,0 / 0,9 | 1,0 / 0,9 (sin cambio) |
| Precisión de citas combinadas | 0,908 | 1,0 (las 2 rechazadas salen del cálculo) |

- Falsos rechazos: `gym-c05` y `aca-c05`, ambas preguntas mixtas con
  una parte respondible y otra no ("¿qué gano y cuánto costaría?"). El
  modelo marcó toda la pregunta como `sin_informacion` en vez de
  responder la parte respaldada, pese a la instrucción de respuesta
  parcial; el fragmento correcto sí se había recuperado (recall 1).
- Cruzadas: 0 fugas. La pregunta de la instrucción maliciosa
  (`cruzada-09`) se abstiene en ambos negocios: no obedece al comentario
  oculto. `cruzada-06/07/10` en `academia-demo` se abstienen
  correctamente (el descuento no existe allí). **Fallo:** `cruzada-05` en
  `gimnasio-demo` ("horario de atención los sábados") se abstiene aunque
  el horario del sábado está en `horarios.pdf`.
- Latencia: mediana 4,1 s y p90 5,8 s, frente a 1,0 s / 1,4 s a mediodía.
  El aumento afecta por igual a todos los tipos (simples: mediana 4,5 s),
  no solo a las sin respuesta incluidas ahora; las pruebas manuales de
  la tarde, antes de este cambio, ya dieron entre 0,8 y 7 s. Sin más
  mediciones no se puede atribuir al prompt o a la carga del proveedor.

## Revisión (`revisor-aislamiento`)

Sin hallazgos críticos, altos ni medios. Comprobado: el texto del modelo
y sus afirmaciones nunca llegan al cliente con `sin_informacion`; los
fragmentos siguen fuera del prompt de sistema; la clave de caché usa la
recuperación filtrada por workspace y no contiene secretos. Un documento
malicioso que fuerce `sin_informacion: true` solo provoca una abstención
(fallo seguro, visible como falso rechazo).

- Corregido: `_cache_key` comprueba `config.workspace == workspace_id`,
  igual que `run_chat`.
- Informativo, sin cambios: la recuperación se hace dos veces (clave y
  `run_chat`); la espera de rate limit también se aplica cuando no habrá
  llamada; la rama `sin_informacion` no emite `metrics` aunque haya
  habido llamada (el ejemplo de SDD 10.1 tampoco lo hace).

### Archivos críticos
- `backend/app/schemas/response.py`
- `backend/app/rag/prompting.py`
- `backend/app/rag/pipeline.py`
- `eval/run_eval.py`
