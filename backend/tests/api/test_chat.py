import json

import pytest
from fastapi.testclient import TestClient

from app.api.deps import get_chunker, get_embedder, get_llm_provider, get_vector_store
from app.chunkers.paragraph import ParagraphChunker
from app.core.interfaces.embedder import Embedder
from app.core.interfaces.llm import LLMError, LLMErrorKind, LLMProvider
from app.main import app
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
    def __init__(
        self,
        response_text: str | None = None,
        error: LLMError | None = None,
        generic_error: Exception | None = None,
    ) -> None:
        self.response_text = response_text
        self.error = error
        self.generic_error = generic_error

    def generate(self, messages, options) -> LLMResponse:
        if self.generic_error is not None:
            raise self.generic_error
        if self.error is not None:
            raise self.error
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


def _parse_sse(text: str) -> list[tuple[str | None, dict | None]]:
    events = []
    for block in text.replace("\r\n", "\n").strip().split("\n\n"):
        if not block.strip():
            continue
        event_type = None
        data_lines = []
        for line in block.splitlines():
            if line.startswith("event:"):
                event_type = line[len("event:") :].strip()
            elif line.startswith("data:"):
                data_lines.append(line[len("data:") :].strip())
        data = json.loads("\n".join(data_lines)) if data_lines else None
        events.append((event_type, data))
    return events


@pytest.fixture
def chat_client(tmp_path):
    store = ChromaVectorStore(tmp_path / "chroma")
    embedder = _FakeEmbedder([1.0, 0.0, 0.0])
    llm = _FakeLLMProvider(response_text='{"respuesta": "no usado", "afirmaciones": []}')

    app.dependency_overrides[get_chunker] = lambda: ParagraphChunker()
    app.dependency_overrides[get_embedder] = lambda: embedder
    app.dependency_overrides[get_vector_store] = lambda: store
    app.dependency_overrides[get_llm_provider] = lambda: llm

    yield TestClient(app), store, embedder, llm

    app.dependency_overrides.clear()


def test_chat_returns_token_sources_metrics_done_on_success(chat_client):
    client, store, embedder, llm = chat_client
    chunk = Chunk(text="La matricula cuesta 30 euros.", file_name="tarifas.pdf", page_number=1, position=0)
    store.add("gimnasio-demo", "tarifas", [chunk], [[1.0, 0.0, 0.0]])
    llm.response_text = (
        '{"respuesta": "La matricula cuesta 30 euros.", '
        '"afirmaciones": [{"texto": "La matricula cuesta 30 euros.", "fuentes": ["chunk-001"]}]}'
    )

    response = client.post("/workspaces/gimnasio-demo/chat", json={"pregunta": "Cuanto cuesta la matricula?"})

    assert response.status_code == 200
    events = _parse_sse(response.text)
    event_types = [event_type for event_type, _ in events]
    assert event_types[-3:] == ["sources", "metrics", "done"]
    assert event_types[:-3] and all(t == "token" for t in event_types[:-3])

    full_text = " ".join(data["text"] for event_type, data in events if event_type == "token")
    assert full_text == "La matricula cuesta 30 euros."

    sources = next(data for event_type, data in events if event_type == "sources")
    assert sources["afirmaciones"][0]["fuentes"] == ["chunk-001"]
    assert sources["fragmentos"][0]["fichero"] == "tarifas.pdf"

    metrics = next(data for event_type, data in events if event_type == "metrics")
    assert metrics["provider"] == "fake"

    done = next(data for event_type, data in events if event_type == "done")
    assert done["status"] == "ok"


def test_chat_returns_result_done_when_no_evidence(chat_client):
    client, store, embedder, llm = chat_client  # noqa: F841 - store stays empty on purpose

    response = client.post("/workspaces/gimnasio-demo/chat", json={"pregunta": "pregunta"})

    events = _parse_sse(response.text)
    assert [event_type for event_type, _ in events] == ["result", "done"]
    assert events[0][1]["status"] == "sin_informacion"


def test_chat_returns_result_done_when_model_declares_sin_informacion(chat_client):
    client, store, embedder, llm = chat_client
    chunk = Chunk(text="Ofrecemos fisioterapia deportiva.", file_name="faq.md", position=0)
    store.add("gimnasio-demo", "faq", [chunk], [[1.0, 0.0, 0.0]])
    llm.response_text = '{"sin_informacion": true, "respuesta": "texto propio del modelo", "afirmaciones": []}'

    response = client.post("/workspaces/gimnasio-demo/chat", json={"pregunta": "Cuanto cuesta la fisioterapia?"})

    events = _parse_sse(response.text)
    assert [event_type for event_type, _ in events] == ["result", "done"]
    assert events[0][1]["status"] == "sin_informacion"
    assert events[0][1]["message"].startswith("No tengo esa informaci")
    assert "texto propio del modelo" not in response.text
    assert events[1][1]["status"] == "sin_informacion"


def test_chat_error_event_never_leaks_exception_text(chat_client):
    client, store, embedder, llm = chat_client
    chunk = Chunk(text="texto", file_name="a.pdf", page_number=1, position=0)
    store.add("gimnasio-demo", "a", [chunk], [[1.0, 0.0, 0.0]])
    secret = "mensaje interno sensible con datos de un fragmento"
    llm.error = LLMError(LLMErrorKind.RATE_LIMIT, secret)

    response = client.post("/workspaces/gimnasio-demo/chat", json={"pregunta": "pregunta"})

    assert secret not in response.text
    events = _parse_sse(response.text)
    assert [event_type for event_type, _ in events] == ["error", "done"]
    assert events[0][1]["code"] == "limite_de_uso"
    assert secret not in events[0][1]["message"]


def test_chat_non_llm_error_still_produces_controlled_error_event(chat_client):
    client, store, embedder, llm = chat_client
    chunk = Chunk(text="texto", file_name="a.pdf", page_number=1, position=0)
    store.add("gimnasio-demo", "a", [chunk], [[1.0, 0.0, 0.0]])
    secret = "traza interna inesperada con datos de un fragmento"
    llm.generic_error = RuntimeError(secret)

    response = client.post("/workspaces/gimnasio-demo/chat", json={"pregunta": "pregunta"})

    assert response.status_code == 200
    assert secret not in response.text
    events = _parse_sse(response.text)
    assert [event_type for event_type, _ in events] == ["error", "done"]
    assert events[0][1]["code"] == "error_interno"
    assert secret not in events[0][1]["message"]


def test_chat_404_for_unknown_workspace(chat_client):
    client, *_ = chat_client

    response = client.post("/workspaces/no-existe/chat", json={"pregunta": "pregunta"})

    assert response.status_code == 404
