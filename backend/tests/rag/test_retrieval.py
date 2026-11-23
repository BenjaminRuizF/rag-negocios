from app.core.config import EmbeddingsConfig, ModeloConfig, RecuperacionConfig, WorkspaceConfig
from app.core.interfaces.embedder import Embedder
from app.rag.retrieval import retrieve
from app.schemas.ingestion import Chunk
from app.stores.chroma import ChromaVectorStore


class _FakeEmbedder(Embedder):
    def __init__(self, vector: list[float]) -> None:
        self._vector = vector

    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        return [self._vector for _ in texts]

    def embed_query(self, text: str) -> list[float]:
        return self._vector


def _make_config(fragmentos: int = 5, umbral: float | None = None) -> WorkspaceConfig:
    return WorkspaceConfig(
        workspace="test-demo",
        modelo=ModeloConfig(proveedor="gemini", nombre="gemini-test"),
        embeddings=EmbeddingsConfig(proveedor="local", nombre="modelo-test"),
        recuperacion=RecuperacionConfig(fragmentos=fragmentos, umbral=umbral),
        mensaje_sin_respuesta="Sin informacion.",
    )


def _seed(store: ChromaVectorStore) -> None:
    chunks = [
        Chunk(text="Lejano", file_name="a.pdf", page_number=1, position=0),
        Chunk(text="Cercano", file_name="a.pdf", page_number=1, position=1),
    ]
    vectors = [[0.0, 1.0, 0.0], [1.0, 0.0, 0.0]]
    store.add("gimnasio-demo", "doc-1", chunks, vectors)


def test_retrieve_assigns_sequential_ids_in_ranked_order(tmp_path):
    store = ChromaVectorStore(tmp_path / "chroma")
    _seed(store)
    embedder = _FakeEmbedder([1.0, 0.0, 0.0])

    fragments = retrieve("gimnasio-demo", "pregunta", _make_config(), embedder, store)

    assert [f.id for f in fragments] == ["chunk-001", "chunk-002"]
    assert fragments[0].chunk.text == "Cercano"
    assert fragments[1].chunk.text == "Lejano"


def test_retrieve_filters_by_umbral(tmp_path):
    store = ChromaVectorStore(tmp_path / "chroma")
    _seed(store)
    embedder = _FakeEmbedder([1.0, 0.0, 0.0])

    fragments = retrieve("gimnasio-demo", "pregunta", _make_config(umbral=0.5), embedder, store)

    assert len(fragments) == 1
    assert fragments[0].chunk.text == "Cercano"


def test_retrieve_without_umbral_returns_all_top_k(tmp_path):
    store = ChromaVectorStore(tmp_path / "chroma")
    _seed(store)
    embedder = _FakeEmbedder([1.0, 0.0, 0.0])

    fragments = retrieve("gimnasio-demo", "pregunta", _make_config(umbral=None), embedder, store)

    assert len(fragments) == 2
