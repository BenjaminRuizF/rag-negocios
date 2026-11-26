# Medición final sobre el conjunto `test`

- **Fecha de aprobación:** 2026-11-26
- **Commit:** (pendiente)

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
