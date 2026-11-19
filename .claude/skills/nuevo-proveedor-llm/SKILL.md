---
name: nuevo-proveedor-llm
description: Usar al crear o modificar un adaptador de proveedor LLM (Gemini u otro futuro) en backend/app/providers.
---

1. Lee backend/app/core/interfaces/llm.py y la sección 7 de docs/SDD.md.
2. Crea backend/app/providers/<proveedor>.py implementando generate y stream.
3. Normaliza siempre: texto, proveedor, modelo, tokens de entrada y salida,
   motivo de finalización, latencia. Si un dato no existe, None, nunca 0.
4. Traduce los errores del SDK a los errores internos: auth, rate_limit,
   timeout, unavailable, format. Reintenta solo errores transitorios, con
   tenacity y un máximo de 3 intentos.
5. Lee la clave desde la configuración (pydantic-settings), nunca hardcoded.
6. Registra el adaptador en backend/app/core/registry.py.
7. Añade tests en backend/tests/providers/ con el SDK simulado (sin red).
8. Documenta en docs/proveedores.md las diferencias respecto al contrato.
9. Comprueba que ningún módulo de rag/ ni core/ importa el SDK del proveedor.
