import pytest

from app.core.config import EmbeddingsConfig, ModeloConfig, RecuperacionConfig, WorkspaceConfig
from app.core.interfaces.embedder import Embedder
from app.core.interfaces.llm import LLMError, LLMErrorKind, LLMProvider
from app.rag.pipeline import run_chat
from app.schemas.ingestion import Chunk
from app.schemas.llm import LLMResponse
from app.stores.chroma import ChromaVectorStore


class _FakeEmbedder(Embedder):
    def __init__(self, vector: list[float]) -> None:
        self._vector = vector

    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        return [self._vector for _ in texts]

    def embed_query(self, text: str) -> list[float]:
        return self._vector


class _FakeLLMProvider(LLMProvider):
    def __init__(self, response_text: str) -> None:
        self.response_text = response_text
        self.calls: list[tuple] = []

    def generate(self, messages, options) -> LLMResponse:
        self.calls.append((messages, options))
        return LLMResponse(
            text=self.response_text,
            provider="fake",
            model="fake-model",
            input_tokens=1,
            output_tokens=1,
            finish_reason="STOP",
            latency_ms=1.0,
        )

    def stream(self, messages, options):
        yield self.response_text


def _make_config() -> WorkspaceConfig:
    return WorkspaceConfig(
        workspace="gimnasio-demo",
        modelo=ModeloConfig(proveedor="gemini", nombre="gemini-test"),
        embeddings=EmbeddingsConfig(proveedor="local", nombre="modelo-test"),
        recuperacion=RecuperacionConfig(),
        mensaje_sin_respuesta="Sin informacion.",
    )


def test_run_chat_returns_sin_informacion_when_workspace_is_empty(tmp_path):
    store = ChromaVectorStore(tmp_path / "chroma")
    embedder = _FakeEmbedder([1.0, 0.0, 0.0])
    config = _make_config()
    llm = _FakeLLMProvider('{"respuesta": "no deberia llamarse", "afirmaciones": []}')

    result = run_chat("gimnasio-demo", "pregunta", config, embedder, store, llm)

    assert result.status == "sin_informacion"
    assert result.respuesta == config.mensaje_sin_respuesta
    assert llm.calls == []


def test_run_chat_returns_ok_with_valid_citation(tmp_path):
    store = ChromaVectorStore(tmp_path / "chroma")
    chunk = Chunk(text="La matricula cuesta 30 euros.", file_name="tarifas.pdf", page_number=1, position=0)
    store.add("gimnasio-demo", "tarifas", [chunk], [[1.0, 0.0, 0.0]])
    embedder = _FakeEmbedder([1.0, 0.0, 0.0])
    config = _make_config()
    llm = _FakeLLMProvider(
        '{"respuesta": "La matricula cuesta 30 euros.", '
        '"afirmaciones": [{"texto": "La matricula cuesta 30 euros.", "fuentes": ["chunk-001"]}]}'
    )

    result = run_chat("gimnasio-demo", "Cuanto cuesta la matricula?", config, embedder, store, llm)

    assert result.status == "ok"
    assert result.respuesta == "La matricula cuesta 30 euros."
    assert result.afirmaciones[0].fuentes == ["chunk-001"]
    assert result.provider == "fake"
    assert len(llm.calls) == 1


def test_run_chat_filters_hallucinated_citation(tmp_path):
    store = ChromaVectorStore(tmp_path / "chroma")
    chunk = Chunk(text="La matricula cuesta 30 euros.", file_name="tarifas.pdf", page_number=1, position=0)
    store.add("gimnasio-demo", "tarifas", [chunk], [[1.0, 0.0, 0.0]])
    embedder = _FakeEmbedder([1.0, 0.0, 0.0])
    config = _make_config()
    llm = _FakeLLMProvider(
        '{"respuesta": "Dato con cita alucinada.", '
        '"afirmaciones": [{"texto": "Dato con cita alucinada.", "fuentes": ["chunk-099"]}]}'
    )

    result = run_chat("gimnasio-demo", "pregunta", config, embedder, store, llm)

    assert result.status == "ok"
    assert result.afirmaciones[0].fuentes == []


def test_run_chat_returns_sin_informacion_when_model_declares_it(tmp_path):
    store = ChromaVectorStore(tmp_path / "chroma")
    chunk = Chunk(text="Ofrecemos fisioterapia deportiva.", file_name="faq.md", position=0)
    store.add("gimnasio-demo", "faq", [chunk], [[1.0, 0.0, 0.0]])
    embedder = _FakeEmbedder([1.0, 0.0, 0.0])
    config = _make_config()
    llm = _FakeLLMProvider(
        '{"sin_informacion": true, "respuesta": "texto propio del modelo", '
        '"afirmaciones": [{"texto": "afirmacion que no debe mostrarse", "fuentes": ["chunk-001"]}]}'
    )

    result = run_chat("gimnasio-demo", "Cuanto cuesta la fisioterapia?", config, embedder, store, llm)

    assert result.status == "sin_informacion"
    assert result.respuesta == config.mensaje_sin_respuesta
    assert result.afirmaciones == []
    assert [f.id for f in result.fragments] == ["chunk-001"]
    assert result.provider == "fake"
    assert len(llm.calls) == 1


def test_run_chat_rejects_mismatched_workspace_and_config(tmp_path):
    store = ChromaVectorStore(tmp_path / "chroma")
    embedder = _FakeEmbedder([1.0, 0.0, 0.0])
    config = _make_config()  # config.workspace == "gimnasio-demo"
    llm = _FakeLLMProvider('{"respuesta": "no deberia llamarse", "afirmaciones": []}')

    with pytest.raises(ValueError):
        run_chat("academia-demo", "pregunta", config, embedder, store, llm)

    assert llm.calls == []


def test_run_chat_propagates_format_error_on_invalid_json(tmp_path):
    store = ChromaVectorStore(tmp_path / "chroma")
    chunk = Chunk(text="La matricula cuesta 30 euros.", file_name="tarifas.pdf", page_number=1, position=0)
    store.add("gimnasio-demo", "tarifas", [chunk], [[1.0, 0.0, 0.0]])
    embedder = _FakeEmbedder([1.0, 0.0, 0.0])
    config = _make_config()
    llm = _FakeLLMProvider("esto no es json")

    with pytest.raises(LLMError) as exc_info:
        run_chat("gimnasio-demo", "pregunta", config, embedder, store, llm)

    assert exc_info.value.kind == LLMErrorKind.FORMAT
