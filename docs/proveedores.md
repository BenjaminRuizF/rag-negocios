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

## Segundo proveedor

Pospuesto (SDD v2.2). Candidato inicial: Mistral. Condicionado al calendario.
