import numpy as np
import pytest

from app.embeddings import local as local_module
from app.embeddings.local import LocalEmbedder


class _FakeModel:
    def __init__(self, model_name: str) -> None:
        self.model_name = model_name
        self.calls: list[tuple[list[str], bool]] = []

    def encode(self, texts, normalize_embeddings: bool = False):
        self.calls.append((list(texts), normalize_embeddings))
        return np.array([[float(len(t)), 0.0] for t in texts])


@pytest.fixture
def fake_embedder(monkeypatch):
    monkeypatch.setattr(local_module, "SentenceTransformer", _FakeModel)
    return LocalEmbedder(model_name="fake-model")


def test_embed_documents_adds_passage_prefix_and_normalizes(fake_embedder):
    vectors = fake_embedder.embed_documents(["uno", "dos"])

    texts, normalize_embeddings = fake_embedder._model.calls[0]
    assert texts == ["passage: uno", "passage: dos"]
    assert normalize_embeddings is True
    assert isinstance(vectors, list)
    assert all(isinstance(v, list) for v in vectors)


def test_embed_query_adds_query_prefix_and_normalizes(fake_embedder):
    vector = fake_embedder.embed_query("pregunta")

    texts, normalize_embeddings = fake_embedder._model.calls[0]
    assert texts == ["query: pregunta"]
    assert normalize_embeddings is True
    assert isinstance(vector, list)
    assert all(isinstance(v, float) for v in vector)


@pytest.fixture(scope="module")
def real_embedder():
    return LocalEmbedder()


def test_real_model_embedding_dimension_is_768(real_embedder):
    vector = real_embedder.embed_query("pregunta de prueba")

    assert len(vector) == 768


def test_real_model_ranks_matching_passage_higher(real_embedder):
    query = real_embedder.embed_query("¿Cuánto cuesta el gimnasio al mes?")
    gym_passage, academy_passage = real_embedder.embed_documents(
        [
            "La cuota mensual del gimnasio es de 40 euros.",
            "La matrícula de la academia cuesta 60 euros.",
        ]
    )

    def cosine(a: list[float], b: list[float]) -> float:
        return sum(x * y for x, y in zip(a, b))

    assert cosine(query, gym_passage) > cosine(query, academy_passage)
