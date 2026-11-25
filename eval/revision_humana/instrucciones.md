# Revisión humana del modelo juez (SDD 12.3)

`dev_muestra.csv` contiene 20 respuestas del asistente sobre el conjunto
`dev`, elegidas al azar (muestra estratificada por tipo de pregunta,
semilla 2026) con:

```bash
python eval/revision_humana.py generar --set dev
```

La hoja **no** muestra el veredicto del juez ni ninguna valoración
previa: la revisión es a ciegas. Se abre directamente en Excel
(separador `;`, UTF-8).

## Qué rellenar en cada fila

| Columna | Valores | Criterio |
|---|---|---|
| `humano_exactitud` | `correcta`, `parcial`, `incorrecta` (`no_aplica` ya viene puesto en las preguntas sin respuesta) | Frente a `respuesta_esperada`: `correcta` si contiene la información esencial sin errores (un cálculo bien hecho con datos de los documentos cuenta como correcto); `parcial` si acierta solo una parte o le falta algún dato pedido; `incorrecta` si da datos erróneos o no responde |
| `humano_inventa_dato` | `si`, `no` | `si` si la respuesta da algún dato concreto (precio, fecha, horario, condición, nombre) que no aparece en los fragmentos de `afirmaciones_y_fuentes` ni se deduce de ellos con un cálculo sencillo |
| `humano_afirmaciones_respaldadas` | número | Cuántas de las afirmaciones listadas están respaldadas por el texto de las fuentes que citan (opcional) |
| `notas` | texto libre | Cualquier matiz |

Son los mismos criterios que se le dan al juez (`eval/judge.py`).

## Después

Cuando el juez haya evaluado `dev` (`run_eval.py --set dev --juez`):

```bash
python eval/revision_humana.py acuerdo --muestra eval/revision_humana/dev_muestra.csv --resultados eval/results/dev_<timestamp>.json
```

Calcula el acuerdo juez-humano en exactitud y en datos inventados. Las
filas cuyo veredicto es determinista (abstenciones `sin_informacion`) o
en las que el juez falló no cuentan: no hay veredicto del juez con el que
comparar.
