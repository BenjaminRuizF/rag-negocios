# Proveedores de modelos de lenguaje

Registro de decisiones y condiciones de uso de cada proveedor (SDD, secciones 7 y 18).

## Gemini (principal)

- **Fecha de consulta:** 19 de noviembre de 2026
- **Modelo generador:** `gemini-3.5-flash-lite` — modelo rápido y económico, pensado para alto volumen; dentro de la gama ligera del tier gratuito.
- **Modelo juez:** `gemini-3.8-flash` — modelo Flash más capaz, distinto al generador (sección 12.3 del SDD); misma familia, sesgo declarado.
- **Límites de peticiones por minuto:** _(pendiente — comprobar en aistudio.google.com/rate-limit tras dar de alta la clave; la página oficial de precios ya no publica las cifras)_
- **Límites de peticiones por día:** _(pendiente — idem)_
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
