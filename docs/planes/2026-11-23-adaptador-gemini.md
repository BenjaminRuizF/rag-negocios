# Adaptador Gemini (`providers/gemini.py`)

- **Fecha de aprobación:** 2026-11-23
- **Commit:** (pendiente)

## Contexto

Primer bloque de "backend y fiabilidad" (SDD): el adaptador del único
proveedor LLM decidido (Gemini, tier gratuito). Sigo la skill
`nuevo-proveedor-llm` y el contrato ya fijado en
`backend/app/core/interfaces/llm.py` (`generate`/`stream`, `LLMError` con
`LLMErrorKind`). `backend/scripts/smoke_gemini.py` ya probó a mano que la
clave y el modelo funcionan — este bloque formaliza esa misma llamada
detrás del contrato.

Inspeccioné el SDK instalado (`google-genai==3.6.1`) directamente para no
fiarme de memoria (es una versión posterior a mi fecha de corte):
`google.genai.errors.APIError` (y sus subclases `ClientError`/
`ServerError`) exponen `.code` (HTTP) y `.status` (string tipo
`RESOURCE_EXHAUSTED`, `UNAUTHENTICATED`...); `types.HttpOptions.timeout`
está en **milisegundos**; los mensajes son `types.Content(role=...,
parts=[types.Part(text=...)])`, con roles `"user"`/`"model"` (Gemini no
tiene rol `"system"`: va aparte, en `config.system_instruction`); el
streaming es `client.models.generate_content_stream(...)`.

**Desviación sobre el paso 5 de la skill** ("lee la clave desde la
configuración con pydantic-settings"): `core/config.py` todavía no existe
(sigue aplazado, como en los bloques anteriores). Igual que
`LocalEmbedder` recibe `model_name` y `ChromaVectorStore` recibe
`persist_directory` por constructor en vez de leer `.env` ellos mismos,
`GeminiProvider` recibe `api_key` y `model` ya resueltos — la lectura de
`.env` queda en quien lo construya (hoy, el test/demo; cuando exista
`core/config.py`, esa capa).

## Diseño

### `backend/app/providers/gemini.py`

```python
_ROLE_MAP = {"user": "user", "assistant": "model"}

class GeminiProvider(LLMProvider):
    def __init__(self, api_key: str, model: str) -> None:
        self._client = genai.Client(api_key=api_key)
        self._model = model

    @retry(
        retry=retry_if_exception(_is_transient),
        stop=stop_after_attempt(3),
        wait=wait_exponential(multiplier=1, max=8),
        reraise=True,
    )
    def generate(self, messages, options) -> LLMResponse:
        start = time.monotonic()
        try:
            response = self._client.models.generate_content(
                model=self._model,
                contents=_to_contents(messages),
                config=_to_config(messages, options),
            )
        except errors.APIError as exc:
            raise _translate(exc) from exc
        except Exception as exc:
            raise LLMError(LLMErrorKind.UNAVAILABLE, str(exc)) from exc
        return _to_llm_response(response, self._model, (time.monotonic() - start) * 1000)

    def stream(self, messages, options) -> Iterator[str]:
        try:
            for chunk in self._client.models.generate_content_stream(
                model=self._model, contents=_to_contents(messages), config=_to_config(messages, options)
            ):
                if chunk.text:
                    yield chunk.text
        except errors.APIError as exc:
            raise _translate(exc) from exc
        except Exception as exc:
            raise LLMError(LLMErrorKind.UNAVAILABLE, str(exc)) from exc
```

- **`stream()` no reintenta.** Es la aplicación correcta de la regla del
  SDD 7.3 ("reintentos... evitando repetir operaciones cuando no sea
  seguro"): si ya se han emitido tokens al cliente y la conexión se corta
  a mitad, reintentar duplicaría texto ya mostrado. Solo `generate()`
  (respuesta completa, atómica) se reintenta.
- **Mensajes → Gemini**: `system` se extrae y concatena aparte
  (`config.system_instruction`), nunca entra en `contents`. `user` →
  `"user"`, `assistant` → `"model"`.
- **Normalización** (`_to_llm_response`): `text` (nunca `None`),
  `provider="gemini"`, `model`, `input_tokens`/`output_tokens` desde
  `usage_metadata.prompt_token_count`/`candidates_token_count` (`None` si
  no vienen, nunca `0`), `finish_reason` como el nombre del enum de
  `candidates[0].finish_reason`, `latency_ms` medido alrededor de la
  llamada real.
- **Traducción de errores** (`_translate`): por `.code`/`.status` de
  `APIError` → `auth` (401/403, `UNAUTHENTICATED`/`PERMISSION_DENIED`),
  `rate_limit` (429, `RESOURCE_EXHAUSTED`), `timeout` (504,
  `DEADLINE_EXCEEDED`), `format` (400, `INVALID_ARGUMENT`); cualquier otro
  código o excepción no reconocida del SDK → `unavailable` (nunca se deja
  escapar una excepción cruda del SDK, por la regla de `CLAUDE.md`: el
  núcleo no debe propagar tipos de proveedor).
- **Reintentos**: solo en `rate_limit`/`timeout`/`unavailable`
  (`_is_transient`); nunca en `auth` ni `format` — reintentar una clave
  inválida o una petición mal formada no cambia el resultado.
- **Timeout**: `options.timeout_seconds * 1000` → `types.HttpOptions.timeout`
  (la API lo exige en milisegundos); si `timeout_seconds` es `None`, no se
  fija `http_options` y se usa el valor por defecto del SDK.

### `backend/app/core/registry.py`

Añadir, siguiendo el paso 6 de la skill (a diferencia de chunker/embedder/
vector store, aquí sí hay un segundo proveedor ya previsto por el SDD, así
que el registro no es especulativo):
```python
_PROVIDERS: dict[str, type[LLMProvider]] = {}

def register_provider(identifier: str, provider_cls: type[LLMProvider]) -> None: ...
def get_provider(identifier: str, **kwargs) -> LLMProvider: ...

register_provider("gemini", GeminiProvider)
```

### Tests — `backend/tests/providers/test_gemini.py`

SDK simulado, sin red (paso 7 de la skill): se sustituye
`app.providers.gemini.genai.Client` por un doble de prueba.

1. `generate()` normaliza bien: texto, `provider="gemini"`, tokens,
   `finish_reason`, `latency_ms > 0`.
2. El mensaje `system` se extrae a `system_instruction` y no aparece en
   `contents`; `assistant` se mapea a `"model"`.
3. Un `ClientError` con `code=429, status="RESOURCE_EXHAUSTED"` se
   traduce a `LLMError(kind=RATE_LIMIT)`; uno con `code=401,
   status="UNAUTHENTICATED"` a `AUTH`.
4. Reintentos: la llamada falla dos veces con un error transitorio y
   responde a la tercera → `generate()` devuelve bien (se neutraliza
   `time.sleep` en el test para no esperar de verdad el backoff real).
5. Un error `AUTH` o `FORMAT` **no** se reintenta (se comprueba que el
   doble de prueba solo se invoca una vez).
6. `stream()` produce la secuencia de texto esperada y omite trozos sin
   texto.
7. `get_provider("gemini", api_key=..., model=...)` devuelve una
   instancia de `GeminiProvider`.

### `docs/proveedores.md`

Añadir una nota breve de las diferencias de contrato (paso 8 de la skill):
sin rol `system` nativo (va en `system_instruction`), timeout en ms,
`stream()` sin reintentos.

## Verificación

```bash
cd backend
../.venv/Scripts/python.exe -m pytest tests/providers/test_gemini.py -v
../.venv/Scripts/python.exe -m pytest -q   # suite completa, sigue sin red
grep -rn "google.genai\|from google import genai" app/core app/rag   # debe no dar resultados (paso 9)
```

Demo manual real (única llamada real de esta sesión, con tu confirmación
antes de lanzarla): `GeminiProvider` con la clave y modelo reales de
`.env`, `generate()` con un mensaje `system` + `user` simple, imprimiendo
texto, tokens y `finish_reason` — análogo a `smoke_gemini.py` pero ya
detrás del contrato normalizado.

### Archivos críticos
- `backend/app/providers/gemini.py`
- `backend/app/core/registry.py`
- `backend/tests/providers/test_gemini.py`
- `docs/proveedores.md`
