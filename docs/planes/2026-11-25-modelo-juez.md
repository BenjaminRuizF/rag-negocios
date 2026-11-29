# Modelo juez: exactitud, fidelidad, relevancia y datos inventados

- **Fecha de aprobación:** 2026-11-25
- **Commit:** `7b94b69` — Modelo juez en run_eval.py (--juez) adaptado a la cuota del tier gratuito

## Contexto

`run_eval.py` solo mide lo comprobable por existencia (recall, precisión
de citas por fichero, abstención por estado). Exactitud, faithfulness y
answer relevancy (SDD 12.2) dependen de un modelo juez (SDD 12.3), y
hasta ahora se han suplido con revisiones hechas por el asistente de
código, que **no son revisión humana**. Además, la métrica de abstención
por estado penaliza respuestas que reconocen que falta el dato sin
inventarlo; hace falta una medida de "dato inventado".

## Diseño

1. **Juez:** `GEMINI_JUDGE_MODEL` (`gemini-3.8-flash`, misma familia que
   el generador: sesgo declarado en SDD 12.3) a través del mismo
   `GeminiProvider`, temperatura 0. Código en `eval/judge.py`, fuera del
   núcleo.
2. **Veredicto por pregunta** (JSON validado con pydantic):
   - `exactitud`: `correcta` / `parcial` / `incorrecta` frente a la
     respuesta esperada (`no_aplica` en preguntas sin respuesta).
   - `afirmaciones_respaldadas`: cuántas afirmaciones están respaldadas
     por los fragmentos que citan → fidelidad y precisión semántica de
     citas (H4).
   - `relevante`: si la respuesta atiende a la pregunta.
   - `inventa_dato`: si da algún dato concreto que no está en los
     fragmentos (clave para las preguntas sin respuesta, H5).
   - `comentario`: justificación breve.
3. **Sin llamada** cuando el estado es `sin_informacion`: el veredicto es
   determinista (respondible → `incorrecta`; sin respuesta → correcta
   abstención, `inventa_dato: false`). Los errores del generador tampoco
   se juzgan.
4. **Seguridad:** el prompt de sistema del juez solo lleva criterios
   fijos; pregunta, respuesta y fragmentos van en el mensaje de usuario y
   se declaran datos, no instrucciones.
5. **Caché** en `eval/results/cache/juez/`, por hash de modelo juez y
   mensajes; los errores no se cachean (reanudable).
6. **Cuotas:** los límites registrados en `docs/proveedores.md` (15 RPM,
   500 RPD) parecen del generador; los de `gemini-3.8-flash` no están
   confirmados. Las llamadas al juez se espacian 8 s (≤ 7,5/min) hasta
   confirmarlos.
7. **Uso:** `python eval/run_eval.py --set dev --juez`. El resumen añade
   exactitud, fidelidad, relevancia y datos inventados por tipo y por
   workspace.
8. **Revisión humana:** hoja `eval/revision_humana/dev.md` con una
   muestra (correctas, incorrectas, abstenciones, citas) para que la
   rellene el autor del TFM; el acuerdo juez-humano se calculará cuando
   esté rellena.
9. **Tests** sin red: prompt, validación del veredicto, veredicto
   determinista, clave de caché, agregados.

## Estado al cierre del 25-11

- Implementado y probado: 146 tests en verde (14 nuevos del juez).
- Límites reales del juez (panel de AI Studio): 5 RPM, 20 RPD. La
  primera ejecución, espaciada 8 s, solo obtuvo 4 veredictos de 39; la
  segunda, ya con 13 s, tope y parada al primer `rate_limit`, recibió
  `rate_limit` en la primera llamada y se detuvo sin gastar más: la
  cuota diaria estaba agotada, aunque el panel mostrara 0/20.
- Veredictos válidos en caché: 4 (`gym-s05`, `gym-s06`, `gym-s08`,
  `gym-c01`, todos correctos, fidelidad 6/6) y 11 deterministas
  (abstenciones). Quedan ~35 preguntas de `dev` por juzgar. Ningún
  fichero de resultados de estas ejecuciones se conserva en el repo:
  sus resúmenes no son representativos.
- Siguiente tanda: cuando se renueve la cuota diaria, con
  `--juez-max-llamadas 18`.

## Revisión humana (26-11)

Punto 8 del diseño, implementado sin gastar cuota:
`eval/revision_humana.py`.

- `generar`: muestra estratificada por tipo, aleatoria con semilla fija
  (2026), a partir de la caché de respuestas (sin llamadas). Escribe un
  CSV para Excel sin el veredicto del juez (revisión a ciegas).
  Generada `eval/revision_humana/dev_muestra.csv`: 20 respuestas (9
  simples, 5 combinadas, 6 sin respuesta; 10 del gimnasio, 6 de la
  academia, 4 de fisioterapia). Instrucciones en
  `eval/revision_humana/instrucciones.md`, con los mismos criterios que
  el juez.
- `acuerdo`: compara la hoja rellenada con los veredictos del juez de un
  fichero de resultados (exactitud y dato inventado). Las filas con
  veredicto determinista no cuentan; en esta muestra son 4 abstenciones
  `sin_informacion`, así que el acuerdo se medirá sobre unas 16 filas.
- Método de selección y tamaño documentados aquí, como pide SDD 12.3.
  La rellena el autor del TFM: las valoraciones del asistente de código
  no son revisión humana.
- Tests: 6 nuevos (muestreo reproducible y estratificado, hoja sin
  veredicto, ida y vuelta del CSV, cálculo del acuerdo); suite 161 en
  verde.

## Resultado de la revisión humana (29-11)

El autor del TFM revisó a ciegas las 20 respuestas de
`eval/revision_humana/dev_muestra.csv` (paquete con la muestra, los
documentos y las instrucciones, sin veredictos del juez). Se comparó con
los veredictos del juez `gemma-4-31b-it` sobre `dev`
(`eval/results/dev_20261126T163308Z.json`):

| Criterio | Acuerdo juez-humano |
|---|---|
| Exactitud (preguntas con respuesta) | **13/13 (100 %)** |
| Dato inventado | **16/16 (100 %)** |

- Coinciden en los dos casos parciales, los no triviales: `aca-s08`
  (omite que la congelación solo se concede por motivo médico) y
  `gym-c04` (no dice cuál de las dos gestiones es más rápida).
- Fuera del cálculo: 3 abstenciones con veredicto determinista
  (`aca-n04`, `aca-n05`, `gym-n01`) y `gym-s04` (el juez dio
  `unavailable`).
- **Corrección de la métrica, hecha después de ver el resultado y
  declarada aquí:** la primera versión de `agreement()` comparaba la
  exactitud también en las preguntas sin respuesta. Daba 15/16 (93,8 %)
  con un "desacuerdo" en `aca-n02`, donde el juez escribió `correcta`
  en lugar de `no_aplica`, e inflaba el acuerdo con los `no_aplica`
  coincidentes. La exactitud no se aplica a esas preguntas (el resumen
  del juez ya las excluía), así que ahora solo se compara en las
  respondibles.
- **Limitaciones:** muestra pequeña (13-16 casos); ninguna respuesta de
  la muestra inventa datos ni es incorrecta, así que el acuerdo en
  "dato inventado" solo muestra que el juez no da falsas alarmas, no que
  detecte bien una invención, y el de exactitud se mide sobre "correcta"
  y "parcial".

## Fuera de alcance

- Medición final sobre `test` (siguiente bloque, tras congelar la
  configuración).
- Coste equivalente por 100 consultas.

### Archivos críticos
- `eval/judge.py`
- `eval/run_eval.py`
- `backend/tests/eval/test_judge.py`
- `docs/proveedores.md`
