# Cambio de modelo juez a Gemma 4 31B

- **Fecha de aprobación:** 2026-11-26

## Contexto

`docs/planes/2026-11-25-modelo-juez.md` eligió `gemini-3.8-flash` como
juez. Al usarlo se descubrió que su tier gratuito es de solo 5 RPM y
**20 RPD** (no los 15 RPM/500 RPD del generador, que son de
`gemini-3.5-flash-lite`). Con ~35 preguntas de `dev` y ~20 de `test` por
juzgar, esa cuota exige repartir la evaluación en varios días, lo que no
es viable con la entrega el 30 de noviembre.

## Alternativas consideradas

1. **Mantener `gemini-3.8-flash`.** Ya implementado (`--juez-max-llamadas`
   + caché reanudable lo soportan), pero varios días de calendario para
   terminar `dev`+`test` es demasiado con 4 días de margen.
2. **`gemini-3.1-flash-lite`.** Misma cuota generosa que el generador
   (15 RPM/500 RPD), pero es el modelo predecesor del generador y rinde
   peor en benchmarks — contradice la preferencia de la SDD 12.3 por "uno
   de mayor capacidad" que el generador.
3. **"Gemini Decision 1" (API de Decisiones, lanzada el 11-11-2026).**
   Cuota amplia (200 RPM/10K RPD), pero es una API de decisiones acotadas
   (sí/no, opción múltiple, puntuación de rúbrica) que devuelve
   probabilidades calibradas, **sin generar texto libre**. El juez actual
   (`eval/judge.py`) necesita un `comentario` que justifique el veredicto;
   adoptar esta API exigiría rediseñar el juez. Descartada.
4. **Gemma 4 31B (`gemma-4-31b-it`), elegida.** Familia de modelos
   abiertos de Google (no es "Gemini"), lanzada en abril de 2026; el 31B
   denso está entre los primeros puestos de los rankings de modelos
   abiertos. Límites reales comprobados por el usuario en AI Studio:
   30 RPM, 16 000 TPM, 14 400 RPD — de sobra para juzgar `dev`+`test` en
   una sola sesión. Se sirve por la misma API de Gemini (mismo
   `genai.Client`, mismo endpoint), así que no hizo falta tocar
   `providers/gemini.py`.

## Decisión y desviación declarada

La SDD 12.3 dice literalmente: "el modelo juez será un modelo de Gemini
distinto al generador". Gemma 4 no es un modelo de Gemini — es otra
familia de Google servida por la misma API. Es una desviación real de lo
escrito en la SDD, no solo "misma familia que el generador" como preveía
la 12.3; se declara aquí y en `docs/proveedores.md` en vez de reescribir
la especificación. Como beneficio colateral, al no ser de la familia
Gemini tampoco aplica el sesgo de autoevaluación que la 12.3 ya anticipaba
para un juez de la misma familia que el generador — pero la revisión
humana (SDD 12.3, `eval/revision_humana.py`) sigue siendo necesaria igual,
no se reduce por este cambio.

## Cambios

1. `.env`: `GEMINI_JUDGE_MODEL=gemma-4-31b-it`.
2. `eval/run_eval.py`: `_JUDGE_MIN_SECONDS_BETWEEN_CALLS` de 13 s (pensado
   para 5 RPM/20 RPD) a 10 s. El límite real que manda con Gemma es el
   TPM (16 000), no el RPM ni el RPD: cada llamada del juez son ~2000-2500
   tokens, así que 10 s (≤ 6/min) deja margen. Se quita la mención a
   "20/dia" en la ayuda de `--juez-max-llamadas`, ya no aplica.
3. `eval/judge.py`: docstring y docstring de `Judge` corregidos — ya no
   dice "misma familia que el generador" ni cita los límites de
   `gemini-3.8-flash`.
4. `docs/proveedores.md`: nueva sección con los límites reales de Gemma 4
   y la desviación de la 12.3.
5. No se toca `docs/SDD.md` 12.3: queda como objetivo original; la
   realidad se documenta aquí y en `proveedores.md`, igual que otras
   limitaciones del proyecto.

## Verificación

`pytest` completo (cambio de config/docs, no debería romper nada) y, con
confirmación aparte antes de gastar cuota real, una prueba mínima:
`python eval/run_eval.py --set dev --workspace gimnasio-demo --limit 2
--juez`.

### Archivos críticos
- `.env`
- `eval/run_eval.py`
- `eval/judge.py`
- `docs/proveedores.md`
