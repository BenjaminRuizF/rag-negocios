# Proveedores de modelos de lenguaje

Registro de decisiones y condiciones de uso de cada proveedor (SDD, secciones 7 y 18).

## Gemini (principal)

- **Fecha de consulta:** 19 de noviembre de 2026
- **Modelo generador:** `gemini-3.5-flash-lite` — modelo rápido y económico, pensado para alto volumen; dentro de la gama ligera del tier gratuito.
- **Modelo juez:** `gemini-3.8-flash` — modelo Flash más capaz, distinto al generador (sección 12.3 del SDD); misma familia, sesgo declarado.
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

## Segundo proveedor

Pospuesto (SDD v2.2). Candidato inicial: Mistral. Condicionado al calendario.
