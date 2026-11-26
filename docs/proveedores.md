# Proveedores de modelos de lenguaje

Registro de decisiones y condiciones de uso de cada proveedor (SDD, secciones 7 y 18).

## Gemini (principal)

- **Fecha de consulta:** 19 de noviembre de 2026
- **Modelo generador:** `gemini-3.5-flash-lite` — modelo rápido y económico, pensado para alto volumen; dentro de la gama ligera del tier gratuito.
- **Modelo juez:** `gemma-4-31b-it` — ver más abajo; desviación declarada de la sección 12.3 del SDD.
- **Fecha de comprobación de límites:** 25 de noviembre de 2026, en aistudio.google.com/rate-limit.
- **Límite de peticiones por minuto (RPM):** 15.
- **Límite de peticiones por día (RPD):** 500.
- **Límite de tokens por minuto (TPM):** 250 000.
- **Ámbito de esos límites:** son los del generador
  (`gemini-3.5-flash-lite`).
- **Límites del juez (`gemini-3.8-flash`), comprobados el 25-11-2026 en
  el panel de AI Studio por el usuario:** 5 RPM, 250 000 TPM y **20 RPD**.
  - Una primera ejecución de `run_eval.py --juez` espaciada 8 s
    (7,5/min, por encima del límite) obtuvo solo 4 veredictos de 39:
    `timeout`/`unavailable` al principio y `rate_limit` después. Los
    reintentos del adaptador (hasta 3 por llamada) gastaban cuota extra.
  - Ahora: 13 s entre llamadas (≤ 4,6/min), tope por ejecución con
    `--juez-max-llamadas` y parada al primer `rate_limit`. Lo no evaluado
    queda como `no_evaluado` y la siguiente ejecución lo retoma desde la
    caché.
  - Con 20 RPD, juzgar `dev` (~35 llamadas) y `test` (~20) exige
    repartirlo en varios días.
- Confirmado empíricamente en la primera ejecución completa del conjunto
  `dev` (`eval/run_eval.py`): sin espaciar las llamadas, una tanda de ~40
  preguntas sin pausa agota las 15 RPM y Gemini devuelve `rate_limit` en
  cuanto se agotan los reintentos del adaptador (10 de 50 preguntas
  fallaron así). `run_eval.py` espacia ahora las llamadas reales a un
  mínimo de 4,5 s entre ellas (≤ 13,3/min, con margen) y nunca cachea un
  fallo de `rate_limit` como resultado definitivo — se reintenta en la
  siguiente ejecución.
- **Condiciones de uso de datos (tier gratuito):** confirmado — el contenido enviado en el tier gratuito se usa para mejorar los productos de Google ("Used to improve our products: Yes"); aceptable porque el dataset es público/sintético (sección 7.4 del SDD).

> Nota: `gemini-2.5-flash` y `gemini-2.5-pro` quedan obsoletos a partir del
> 1 de diciembre de 2026 (se redirigen a `3.5-flash-lite` y `3.8-flash`).
> Los modelos más capaces (`gemini-4-*`, `gemini-3.1-pro-preview`) no están
> en el tier gratuito.

> Rellenar tras crear la clave en aistudio.google.com. Comprobar los límites
> y condiciones en la documentación oficial, ya que cambian con frecuencia.

### Adaptador (`backend/app/providers/gemini.py`) — diferencias respecto al contrato

- Gemini no tiene rol `system` nativo: los mensajes `Message(role="system", ...)`
  se extraen y se concatenan en `config.system_instruction`, nunca entran en
  la lista de `contents`. `assistant` se mapea al rol `"model"` de Gemini.
- `GenerationOptions.timeout_seconds` se convierte a milisegundos
  (`types.HttpOptions.timeout`), que es la unidad que exige el SDK.
- `generate()` reintenta hasta 3 veces (backoff exponencial) solo errores
  transitorios (`rate_limit`, `timeout`, `unavailable`); `auth` y `format`
  nunca se reintentan. `stream()` no reintenta nunca, aunque el error sea
  transitorio: reintentar a mitad de un streaming ya iniciado duplicaría
  texto ya entregado al cliente.
- Cualquier excepción del SDK no reconocida se traduce a `unavailable` en
  vez de propagarse tal cual, para no filtrar tipos de excepción internos
  del proveedor fuera de `providers/`.

## Modelo juez: Gemma 4 (desviación de la SDD 12.3)

- **Fecha de la decisión:** 26 de noviembre de 2026.
- **Modelo:** `gemma-4-31b-it`, vía la misma `GeminiProvider`/`google.genai`
  (Gemma se sirve por la API de Gemini con el mismo cliente y endpoint; no
  hizo falta tocar `providers/gemini.py`).
- **Límites reales, comprobados por el usuario el 26-11-2026 en el panel
  de AI Studio:** 30 RPM, 16 000 TPM, 14 400 RPD.
- **El límite que manda es el TPM, no el RPM ni el RPD:** cada llamada del
  juez (prompt de sistema + fragmentos + hasta 600 tokens de salida) son
  ~2000-2500 tokens; `run_eval.py` espacia las llamadas 10 s (≤ 6/min) para
  quedar con margen bajo 16 000 TPM.
- **Por qué no es un modelo de Gemini (SDD 12.3 dice literalmente "un
  modelo de Gemini distinto al generador"):** el candidato de Gemini
  (`gemini-3.8-flash`) tiene una cuota de solo 20 peticiones/día — con
  ~35 preguntas de `dev` y ~20 de `test`, juzgarlo todo exigía repartirlo
  en varios días, inviable con la entrega el 30 de noviembre. Se
  descartaron también `gemini-3.1-flash-lite` (misma cuota generosa que el
  generador, pero es su predecesor y rinde peor — contradice la
  preferencia de la 12.3 por "uno de mayor capacidad") y "Gemini Decision
  1" (API de decisiones acotadas, sin texto libre: el juez necesita
  justificar el veredicto con un comentario, algo que esa API no genera).
- **Gemma 4 es la familia de modelos abiertos de Google (no es "Gemini"),
  lanzada en abril de 2026**, con el 31B (denso) entre los primeros
  puestos de los rankings de modelos abiertos. Al no pertenecer a la
  familia Gemini, evita el sesgo de autoevaluación que la 12.3 ya preveía
  si el juez fuera de la misma familia que el generador — pero sigue
  siendo una desviación de lo que dice el SDD literalmente, declarada
  aquí en vez de reescrita en la especificación. Detalle de la decisión en
  `docs/planes/2026-11-26-modelo-juez-gemma.md`.

## Segundo proveedor

Pospuesto (SDD v2.2). Candidato inicial: Mistral. Condicionado al calendario.
