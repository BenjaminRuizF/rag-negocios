# Falsos rechazos en preguntas sin_respuesta (dev set)

- **Fecha:** 2026-11-26

## Hallazgo

La evaluación limpia del `dev` set (`eval/results/dev_20261126T163308Z.json`)
midió `rechazo_correcto: 0.6` en el tipo `sin_respuesta`: 6 de 15
preguntas sin respuesta esperada recibieron `status: ok` en vez de
`sin_informacion`.

Revisadas una a una, ninguna inventa un dato:

- 4 casos (`gym-n03`, `gym-n04`, `aca-n01`, `aca-n02`) responden con el
  dato exacto pedido ausente, pero mencionan información relacionada que
  sí existe en los fragmentos (p. ej. "no se especifica el horario de
  crossfit, pero sí hay clases de crossfit"). Es correcto en el fondo
  (coincide con SDD 9.1, "reconocer explícitamente cuándo falta
  información"), pero no usa el `mensaje_sin_respuesta` exacto del
  workspace — mezcla ese reconocimiento con texto libre del modelo.
- `fis-n03` (taller de suelo pélvico) parece una pregunta mal etiquetada
  en el dataset: el documento sí contiene una respuesta real ("fechas
  por confirmar"), así que no es un caso de falta de información.
- `fis-n02` quedó sin veredicto del juez (uno de los 3 errores
  `unavailable` restantes de esa tanda).

## Decisión

Se deja el comportamiento actual sin tocar el prompt. Razones:

- No hay invención de datos (precios, fechas, condiciones) en ningún
  caso — la regla dura de `CLAUDE.md` ("nunca se inventa un dato que el
  documento no contiene") no se rompe.
- Forzar `sin_informacion: true` en cuanto falte el dato exacto pedido,
  aunque haya información relacionada en los fragmentos, sería más
  estricto pero menos útil para un usuario real preguntando sobre un
  negocio.
- Con 4 días hasta la entrega, no es tiempo bien gastado ajustar el
  prompt de abstención para un matiz que no afecta a la fiabilidad
  factual.

No se corrige el dataset (`fis-n03`) en este bloque; queda anotado para
el bloque de experimentación/SDD 12.6 (taxonomía de fallos), donde
tiene más sentido revisar el dataset de evaluación en conjunto.
