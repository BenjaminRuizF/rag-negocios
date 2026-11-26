import time
from collections.abc import Iterator

from google import genai
from google.genai import errors, types
from tenacity import retry, retry_if_exception, stop_after_attempt, wait_exponential

from app.core.interfaces.llm import LLMError, LLMErrorKind, LLMProvider
from app.schemas.llm import GenerationOptions, LLMResponse, Message

_ROLE_MAP = {"user": "user", "assistant": "model"}

_AUTH_STATUSES = {"UNAUTHENTICATED", "PERMISSION_DENIED"}
_RATE_LIMIT_STATUSES = {"RESOURCE_EXHAUSTED"}
_TIMEOUT_STATUSES = {"DEADLINE_EXCEEDED"}
_FORMAT_STATUSES = {"INVALID_ARGUMENT", "FAILED_PRECONDITION"}

_TRANSIENT_KINDS = {LLMErrorKind.RATE_LIMIT, LLMErrorKind.TIMEOUT, LLMErrorKind.UNAVAILABLE}


def _is_transient(exc: BaseException) -> bool:
    return isinstance(exc, LLMError) and exc.kind in _TRANSIENT_KINDS


def _translate(exc: errors.APIError) -> LLMError:
    if exc.code in (401, 403) or exc.status in _AUTH_STATUSES:
        kind = LLMErrorKind.AUTH
    elif exc.code == 429 or exc.status in _RATE_LIMIT_STATUSES:
        kind = LLMErrorKind.RATE_LIMIT
    elif exc.code == 504 or exc.status in _TIMEOUT_STATUSES:
        kind = LLMErrorKind.TIMEOUT
    elif exc.code == 400 or exc.status in _FORMAT_STATUSES:
        kind = LLMErrorKind.FORMAT
    else:
        kind = LLMErrorKind.UNAVAILABLE
    return LLMError(kind, str(exc.message or exc))


def _system_instruction(messages: list[Message]) -> str | None:
    system_parts = [message.content for message in messages if message.role == "system"]
    return "\n\n".join(system_parts) if system_parts else None


def _to_contents(messages: list[Message]) -> list[types.Content]:
    return [
        types.Content(role=_ROLE_MAP[message.role], parts=[types.Part(text=message.content)])
        for message in messages
        if message.role != "system"
    ]


def _to_config(messages: list[Message], options: GenerationOptions) -> types.GenerateContentConfig:
    http_options = None
    if options.timeout_seconds is not None:
        http_options = types.HttpOptions(timeout=int(options.timeout_seconds * 1000))
    response_mime_type = "application/json" if options.response_json_schema is not None else None
    return types.GenerateContentConfig(
        system_instruction=_system_instruction(messages),
        temperature=options.temperature,
        max_output_tokens=options.max_output_tokens,
        http_options=http_options,
        response_mime_type=response_mime_type,
        response_json_schema=options.response_json_schema,
    )


def _to_llm_response(response, model: str, latency_ms: float) -> LLMResponse:
    usage = response.usage_metadata
    finish_reason = None
    if response.candidates:
        reason = response.candidates[0].finish_reason
        finish_reason = reason.name if reason is not None else None
    return LLMResponse(
        text=response.text or "",
        provider="gemini",
        model=model,
        input_tokens=usage.prompt_token_count if usage else None,
        output_tokens=usage.candidates_token_count if usage else None,
        finish_reason=finish_reason,
        latency_ms=latency_ms,
    )


class GeminiProvider(LLMProvider):
    def __init__(self, api_key: str, model: str) -> None:
        self._client = genai.Client(api_key=api_key)
        self._model = model

    @retry(
        retry=retry_if_exception(_is_transient),
        stop=stop_after_attempt(5),
        wait=wait_exponential(multiplier=1, max=15),
        reraise=True,
    )
    def generate(self, messages: list[Message], options: GenerationOptions) -> LLMResponse:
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

    def stream(self, messages: list[Message], options: GenerationOptions) -> Iterator[str]:
        try:
            for chunk in self._client.models.generate_content_stream(
                model=self._model,
                contents=_to_contents(messages),
                config=_to_config(messages, options),
            ):
                if chunk.text:
                    yield chunk.text
        except errors.APIError as exc:
            raise _translate(exc) from exc
        except Exception as exc:
            raise LLMError(LLMErrorKind.UNAVAILABLE, str(exc)) from exc
