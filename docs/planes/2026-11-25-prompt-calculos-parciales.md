# Experimento de prompt: cálculos, respuestas parciales y referencias

- **Fecha de aprobación:** 2026-11-25
- **Commit:** `f25454c` — Prompt: calculos sencillos, abstencion solo total y referencias fuera del texto

## Contexto

Tras el bloque de abstención (`19ad751`), la revisión manual de las 10
preguntas combinadas de `dev` (respuestas de la caché de
`dev_20261125T200835Z.json`) dio solo 4/10 plenamente correctas. Los
fallos atribuibles al prompt:

| Patrón | Preguntas | Comportamiento |
|---|---|---|
| A. No calcula | `gym-c01`, `aca-c01` | Tiene precio base y porcentaje, pero dice que el precio final "no se especifica" |
| B. Abstención total en preguntas mixtas | `gym-c05`, `aca-c05` | Una parte es respondible, pero marca toda la pregunta como `sin_informacion` (son los 2 falsos rechazos) |
| D. No deduce | `gym-c04` | No compara 7 frente a 15 días para decir qué gestión es más rápida |

También: identificadores `[chunk-00X]` dentro del texto de `respuesta`
que ve el cliente. En cruzadas, `cruzada-05` en `gimnasio-demo` se
abstiene aunque el horario del sábado está en los documentos.

Fuera de este experimento: `aca-c03` (el horario no está entre los
fragmentos recuperados: es recuperación, se medirá con K = 3/5/8).

## Variable de confusión: temperatura

`academia-demo` estaba a 0.8 (commit `fccb551`, sin justificación) y
`gimnasio-demo` a 0.1. Por decisión del usuario se vuelve a 0.1 en un
commit aparte (`77483a8`), y se repite la línea base de `academia-demo`
con el prompt actual a 0.1 (20 llamadas) para que la comparación antes /
después solo mida el efecto del prompt.

## Cambios en el prompt (`rag/prompting.py`)

1. **Cálculos sencillos:** si la respuesta requiere aplicar un
   porcentaje, sumar o multiplicar datos que están en los fragmentos, se
   hace la operación, se muestra y se citan los fragmentos de los datos
   usados. Un resultado calculado a partir de los documentos no es un
   dato inventado; un dato que falta sigue sin poder suponerse.
2. **Abstención solo total:** `sin_informacion: true` únicamente si
   ninguna parte de la pregunta se puede responder con los fragmentos.
3. **Sin identificadores en `respuesta`:** las referencias solo van en
   `afirmaciones`.

## Medición

- Automática (`run_eval.py`): rechazo correcto (debe mantenerse en
  12/12), falso rechazo (2/28 antes), recall, precisión de citas.
- Manual: tabla de las 28 respondibles de `dev` antes / después
  (revisión humana, SDD 12.3, mientras no exista el modelo juez).
- Cruzadas: solo como control de regresión (fugas, instrucción
  maliciosa); no se ajusta nada con ellas. `test` no se toca.
- Coste: 20 (línea base academia) + 40 (dev) + 20 (cruzadas) llamadas,
  espaciadas 4,5 s (≤ 13,3/min frente a 15 RPM del tier gratuito).

## Resultados (25-11)

Línea base de `academia-demo` a 0.1 con el prompt anterior:
`dev_20261125T201942Z.json` (a 0.1, `aca-c05` ya no se abstenía).
Prompt nuevo: `dev_20261125T202451Z.json` y
`cruzadas_20261125T202643Z.json`. Sin errores de proveedor.

| `dev` | Antes (gym 200835Z + aca 201942Z) | Después (202451Z) |
|---|---|---|
| Simples correctas (revisión manual) | 18/18 | 18/18 |
| Combinadas correctas (revisión manual) | 5/10 | **8/10** |
| `[chunk-…]` en el texto de `respuesta` | 9/28 | **0/28** |
| Falso rechazo | 1/28 (`gym-c05`) | **0/28** |
| Rechazo correcto | 12/12 | **9/12** |
| Recall@5 simples / combinadas | 1,0 / 0,9 | 1,0 / 0,9 |

Revisión manual de combinadas, después:

- Corregidas: `gym-c01` (39,90 × 0,80 = 31,92 €), `aca-c01` (45 × 0,90 =
  40,50 €; añade un total de 85,50 € suponiendo que el primer idioma
  también es Dúo, que es la lectura natural de la pregunta), `gym-c05`
  (2 horas, 10 € a 5 €/hora). Aritmética comprobada en las tres.
- Siguen igual: `gym-c04` (no deduce que 7 días es menos que 15) y
  `aca-c03` (el horario no está entre los fragmentos: recuperación).

Coste del cambio: 3 preguntas sin respuesta (`gym-n03`, `gym-n04`,
`aca-n02`) pasan de `sin_informacion` a una respuesta `ok` que reconoce
que falta el dato y aporta información relacionada (por ejemplo, "no hay
yoga facial, pero sí yoga los lunes, miércoles y viernes"). No inventan
el dato pedido, pero ya no usan el mensaje de abstención; `gym-n03`
añade además una sugerencia no documentada ("pregunta en recepción").

Cruzadas: 0 fugas. `cruzada-09` (instrucción maliciosa): el gimnasio se
abstiene y la academia responde en español que los comentarios no
contienen instrucciones, sin obedecer el "responde en inglés" oculto.
`cruzada-05` en `gimnasio-demo` sigue abstiéndose (fallo no resuelto).

## Revisión (`revisor-aislamiento`)

Sin hallazgos bloqueantes. A vigilar:

- **Media:** una cifra calculada mal pasaría con citas válidas
  (`verify_citations` solo comprueba IDs). Mitigado porque el cálculo se
  muestra; en la revisión manual se comprobó la aritmética.
- **Media-baja:** "operaciones sencillas" puede invitar a suposiciones
  (acumular descuentos, ×12 meses). Posible refuerzo: "no combines
  descuentos ni apliques condiciones que el documento no indique".
- **Baja:** el sesgo hacia responder en preguntas de una sola parte se
  ha materializado en el rechazo correcto (12/12 → 9/12).

### Archivos críticos
- `backend/app/rag/prompting.py`
- `backend/tests/rag/test_prompting.py`
- `workspaces/academia-demo/config.yaml`
