# Medición final sobre el conjunto `test`

- **Fecha de aprobación:** 2026-11-26
- **Commit:** `631496b` (version evaluada) y `483b26f` (resultados)

## Contexto

SDD 12.1 y la regla "evaluación honesta" de `CLAUDE.md`: los parámetros
se han ajustado solo con `dev` (prompt `f25454c`, temperatura 0.1 en los
tres negocios, K = 5, fragmentos de 800/100, umbral `null`); `test` se
reserva para la medición final y **no se ajusta nada a partir de él**.
Hasta ahora no se ha generado ni una respuesta sobre `test` (el único
contacto fue comprobar, sin LLM, que los fragmentos clave de
`fisioterapia-demo` existen en el índice).

## Diseño

1. **Congelar:** la versión evaluada es el commit de este plan; el índice
   no cambia (13, 12 y 17 fragmentos, comprobado antes de medir).
2. **Trazabilidad (RNF9):** `run_eval.py` guarda en cada resultado el
   commit, si el árbol de trabajo estaba limpio y la configuración
   completa de cada negocio evaluado.
3. **Ejecución:**
   - `python eval/run_eval.py --set test --juez`: 25 preguntas (10 + 10 + 5)
     con el generador (~25 llamadas, 4,5 s entre ellas, ≤ 13,3/min frente
     a 15 RPM) y el juez Gemma 4 31B (≤ 25 llamadas, 10 s, ≤ 6/min frente
     a 16 000 TPM).
   - `python eval/run_eval.py --cruzadas`: las 13 cruzadas; con el prompt y
     el índice sin cambios desde su última ejecución, deberían salir de la
     caché (0 llamadas) y quedar registradas con esta versión.
   - Si hay errores transitorios (`unavailable`), se reintentan solo esas
     preguntas volviendo a ejecutar el mismo comando (caché reanudable).
4. **Informe:** resultados por tipo y por negocio, comparados con `dev`
   (`dev_20261126T163308Z.json`), sin reinterpretarlos para mejorar las
   cifras. Si aparecen fallos, se clasifican (SDD 12.6) pero no se
   corrigen sobre `test`.

### Archivos críticos
- `eval/run_eval.py`
- `backend/tests/eval/test_run_eval.py`
- `eval/results/test_<timestamp>.json`, `eval/results/cruzadas_<timestamp>.json`

## Ejecución (26-11)

- **Versión evaluada:** commit `631496b`, árbol limpio (registrado en la
  trazabilidad de cada fichero). Generador `gemini-3.5-flash-lite`, juez
  `gemma-4-31b-it`.
- **Incidencia:** la primera ejecución usó como juez `gemini-3.8-flash`
  porque el `.env` de esta copia no tenía el cambio a Gemma (el `.env`
  no está en git; el cambio se hizo en otra copia). Su parte del juez
  falló por cuota y no se conserva; la del generador sí era válida y
  quedó en caché. Se corrigió `GEMINI_JUDGE_MODEL` en el `.env` local y
  se repitió con 0 llamadas al generador.
- **Errores transitorios del juez:** 4 `unavailable` en la primera
  ejecución con Gemma, reintentados dos veces con el mismo comando: queda
  1 (`gym-c07`) sin veredicto.
- **Resultados finales:** `eval/results/test_20261126T224849Z.json` (25
  preguntas, 24 juzgadas) y `eval/results/cruzadas_20261126T222154Z.json`
  (13 cruzadas, todas desde la caché). Las ejecuciones intermedias no se
  conservan en el repo.

## Resultados: `test` frente a `dev`

| Métrica | `dev` (`dev_20261126T163308Z`) | `test` (`test_20261126T224849Z`) |
|---|---|---|
| Recall@5 simples / combinadas | 1,0 / 0,92 | 0,88 / 0,89 |
| Exactitud correcta (juez), simples | 95 % | **100 %** (8/8) |
| Exactitud correcta (juez), combinadas | 75 % | **38 %** (3/8; 4 parciales, 1 incorrecta) |
| Exactitud correcta (juez), global respondibles | 88 % | **69 %** (11/16) |
| Fidelidad (afirmaciones respaldadas) | 98 % | 97 % |
| Dato inventado en preguntas sin respuesta | 0 % | **0 %** (0/8) |
| Dato inventado en respondibles | 0 % | 6 % (1/16: `gym-c09`) |
| Falso rechazo | 1/35 | **0/17** |
| Rechazo correcto (estado `sin_informacion`) | 60 % | 75 % (6/8; academia y fisioterapia 100 %, gimnasio 1/3) |
| Fugas entre negocios (cruzadas) | 0/13 | **0/13** |
| Latencia mediana / p90 | 3,5 s / 5,8 s | 0,8 s / 1,1 s |

**Lectura:** las preguntas simples y el aislamiento se sostienen en
`test`; las combinadas caen claramente respecto a `dev`, así que el
ajuste de prompt sobre `dev` no generaliza del todo a ellas. Con 8
combinadas por conjunto, la diferencia es indicativa, no estadística
(SDD 12.1). La latencia de `test` es mucho menor, pero se midió en otro
momento del día: no es comparable como efecto del sistema.

## Fallos de `test` clasificados (SDD 12.6), sin corregir

| Pregunta | Veredicto | Tipo de fallo |
|---|---|---|
| `gym-c06` | parcial | Recuperación incorrecta: se recupera el cambio de cuota pero no el precio de la Premium (54,90 €), así que no lo da |
| `fis-c04` | parcial | Recuperación incorrecta: no recupera el precio del bono (180 €) para calcular 36 €; mismo patrón que `fis-c01` en `dev` |
| `aca-c09` | parcial | Modelo: calcula el segundo idioma pero no suma el total pedido |
| `aca-c08` | parcial | Pregunta ambigua / modelo prudente: no da precio porque la modalidad no se indica; la respuesta esperada supone Individual |
| `gym-c09` | incorrecta, dato inventado | Modelo que interpreta mal el contexto: divide los 5 €/hora entre dos socios (2,50 € cada uno), una condición que el documento no dice; además no se recupera el horario del sábado (recall 0). Es el riesgo de "suposiciones disfrazadas de cálculo" que señaló la revisión del experimento de prompt |
| `gym-n07`, `gym-n09` | sin respuesta con estado `ok` | Reconocen que falta el dato y no inventan nada, pero no usan el mensaje de abstención (decisión de `2026-11-26-falsos-rechazos-sin-respuesta.md`) |

No se ajusta nada a partir de estos fallos: `test` es la medición final.
