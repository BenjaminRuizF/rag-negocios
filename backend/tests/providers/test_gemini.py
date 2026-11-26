from types import SimpleNamespace

import pytest
from google.genai import errors

from app.core.interfaces.llm import LLMError, LLMErrorKind
from app.core.registry import get_provider
from app.providers.gemini import GeminiProvider
from app.schemas.llm import GenerationOptions, Message


def _make_response(text="Hola", prompt_tokens=10, output_tokens=5, finish_reason_name="STOP"):
    finish_reason = SimpleNamespace(name=finish_reason_name) if finish_reason_name else None
    usage = SimpleNamespace(prompt_token_count=prompt_tokens, candidates_token_count=output_tokens)
    candidate = SimpleNamespace(finish_reason=finish_reason)
    return SimpleNamespace(text=text, usage_metadata=usage, candidates=[candidate])


class _FakeModels:
    def __init__(self, generate_side_effect=None, stream_chunks=None):
        self.generate_calls: list[dict] = []
        self.generate_side_effect = generate_side_effect if generate_side_effect is not None else [_make_response()]
        self.stream_chunks = stream_chunks if stream_chunks is not None else []

    def generate_content(self, model, contents, config):
        self.generate_calls.append({"model": model, "contents": contents, "config": config})
        effect = self.generate_side_effect[len(self.generate_calls) - 1]
        if isinstance(effect, Exception):
            raise effect
        return effect

    def generate_content_stream(self, model, contents, config):
        yield from self.stream_chunks


class _FakeClient:
    def __init__(self, models: _FakeModels) -> None:
        self.models = models


def _install_fake_client(monkeypatch, models: _FakeModels) -> None:
    monkeypatch.setattr("app.providers.gemini.genai.Client", lambda api_key: _FakeClient(models))


def test_generate_normalizes_response(monkeypatch):
    models = _FakeModels(
        generate_side_effect=[_make_response(text="Respuesta", prompt_tokens=12, output_tokens=7)]
    )
    _install_fake_client(monkeypatch, models)

    provider = GeminiProvider(api_key="fake", model="gemini-test")
    response = provider.generate([Message(role="user", content="Hola")], GenerationOptions())

    assert response.text == "Respuesta"
    assert response.provider == "gemini"
    assert response.model == "gemini-test"
    assert response.input_tokens == 12
    assert response.output_tokens == 7
    assert response.finish_reason == "STOP"
    assert response.latency_ms >= 0
    assert len(models.generate_calls) == 1


def test_system_message_extracted_and_assistant_mapped_to_model(monkeypatch):
    models = _FakeModels(generate_side_effect=[_make_response()])
    _install_fake_client(monkeypatch, models)

    provider = GeminiProvider(api_key="fake", model="gemini-test")
    provider.generate(
        [
            Message(role="system", content="Eres un asistente."),
            Message(role="user", content="Hola"),
            Message(role="assistant", content="Hola, en que ayudo?"),
        ],
        GenerationOptions(),
    )

    call = models.generate_calls[0]
    assert call["config"].system_instruction == "Eres un asistente."
    assert [content.role for content in call["contents"]] == ["user", "model"]


def test_rate_limit_error_translated_and_retried_until_exhausted(monkeypatch):
    exc = errors.ClientError(code=429, response_json={"status": "RESOURCE_EXHAUSTED", "message": "Quota exceeded"})
    models = _FakeModels(generate_side_effect=[exc, exc, exc, exc, exc])
    _install_fake_client(monkeypatch, models)
    monkeypatch.setattr("time.sleep", lambda seconds: None)

    provider = GeminiProvider(api_key="fake", model="gemini-test")

    with pytest.raises(LLMError) as exc_info:
        provider.generate([Message(role="user", content="Hola")], GenerationOptions())

    assert exc_info.value.kind == LLMErrorKind.RATE_LIMIT
    assert len(models.generate_calls) == 5


def test_retries_transient_error_then_succeeds(monkeypatch):
    transient = errors.ServerError(code=503, response_json={"status": "UNAVAILABLE", "message": "Unavailable"})
    success = _make_response(text="Al tercer intento")
    models = _FakeModels(generate_side_effect=[transient, transient, success])
    _install_fake_client(monkeypatch, models)
    monkeypatch.setattr("time.sleep", lambda seconds: None)

    provider = GeminiProvider(api_key="fake", model="gemini-test")
    response = provider.generate([Message(role="user", content="Hola")], GenerationOptions())

    assert response.text == "Al tercer intento"
    assert len(models.generate_calls) == 3


def test_auth_error_translated_and_not_retried(monkeypatch):
    exc = errors.ClientError(code=401, response_json={"status": "UNAUTHENTICATED", "message": "Invalid API key"})
    models = _FakeModels(generate_side_effect=[exc])
    _install_fake_client(monkeypatch, models)

    provider = GeminiProvider(api_key="fake", model="gemini-test")

    with pytest.raises(LLMError) as exc_info:
        provider.generate([Message(role="user", content="Hola")], GenerationOptions())

    assert exc_info.value.kind == LLMErrorKind.AUTH
    assert len(models.generate_calls) == 1


def test_format_error_translated_and_not_retried(monkeypatch):
    exc = errors.ClientError(code=400, response_json={"status": "INVALID_ARGUMENT", "message": "Bad request"})
    models = _FakeModels(generate_side_effect=[exc])
    _install_fake_client(monkeypatch, models)

    provider = GeminiProvider(api_key="fake", model="gemini-test")

    with pytest.raises(LLMError) as exc_info:
        provider.generate([Message(role="user", content="Hola")], GenerationOptions())

    assert exc_info.value.kind == LLMErrorKind.FORMAT
    assert len(models.generate_calls) == 1


def test_response_json_schema_sets_structured_output(monkeypatch):
    models = _FakeModels(generate_side_effect=[_make_response(text='{"ok": true}')])
    _install_fake_client(monkeypatch, models)
    schema = {"type": "object", "properties": {"ok": {"type": "boolean"}}, "required": ["ok"]}

    provider = GeminiProvider(api_key="fake", model="gemini-test")
    provider.generate([Message(role="user", content="Hola")], GenerationOptions(response_json_schema=schema))

    config = models.generate_calls[0]["config"]
    assert config.response_mime_type == "application/json"
    assert config.response_json_schema == schema


def test_no_response_json_schema_leaves_structured_output_unset(monkeypatch):
    models = _FakeModels(generate_side_effect=[_make_response()])
    _install_fake_client(monkeypatch, models)

    provider = GeminiProvider(api_key="fake", model="gemini-test")
    provider.generate([Message(role="user", content="Hola")], GenerationOptions())

    config = models.generate_calls[0]["config"]
    assert config.response_mime_type is None
    assert config.response_json_schema is None


def test_stream_yields_text_chunks_and_skips_empty(monkeypatch):
    chunks = [SimpleNamespace(text="Hola"), SimpleNamespace(text=None), SimpleNamespace(text=" mundo")]
    models = _FakeModels(stream_chunks=chunks)
    _install_fake_client(monkeypatch, models)

    provider = GeminiProvider(api_key="fake", model="gemini-test")
    result = list(provider.stream([Message(role="user", content="Hola")], GenerationOptions()))

    assert result == ["Hola", " mundo"]


def test_registry_resolves_gemini_provider(monkeypatch):
    monkeypatch.setattr("app.providers.gemini.genai.Client", lambda api_key: _FakeClient(_FakeModels()))

    provider = get_provider("gemini", api_key="fake", model="gemini-test")

    assert isinstance(provider, GeminiProvider)
