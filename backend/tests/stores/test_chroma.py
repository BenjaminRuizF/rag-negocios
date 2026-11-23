import pytest

from app.schemas.ingestion import Chunk
from app.stores.chroma import ChromaVectorStore


@pytest.fixture
def store(tmp_path):
    return ChromaVectorStore(tmp_path / "chroma")


def make_chunk(
    text: str,
    position: int,
    file_name: str = "doc.pdf",
    page_number: int | None = 1,
    section: str | None = None,
) -> Chunk:
    return Chunk(text=text, file_name=file_name, page_number=page_number, section=section, position=position)


def test_add_and_search_round_trip(store):
    chunks = [make_chunk("La cuota basica cuesta 29,90 euros.", 0)]
    vectors = [[1.0, 0.0, 0.0]]
    store.add("gimnasio-demo", "doc-1", chunks, vectors)

    results = store.search("gimnasio-demo", [1.0, 0.0, 0.0], top_k=5)

    assert len(results) == 1
    chunk, distance = results[0]
    assert chunk.text == "La cuota basica cuesta 29,90 euros."
    assert chunk.file_name == "doc.pdf"
    assert chunk.page_number == 1
    assert chunk.position == 0
    assert distance == pytest.approx(0.0, abs=1e-6)


def test_isolation_between_workspaces(store):
    store.add("gimnasio-demo", "doc-1", [make_chunk("Matricula 30 euros.", 0)], [[1.0, 0.0, 0.0]])

    results = store.search("academia-demo", [1.0, 0.0, 0.0], top_k=5)

    assert results == []


def test_delete_is_selective(store):
    store.add("gimnasio-demo", "doc-1", [make_chunk("Documento uno.", 0)], [[1.0, 0.0, 0.0]])
    store.add("gimnasio-demo", "doc-2", [make_chunk("Documento dos.", 0)], [[0.0, 1.0, 0.0]])

    store.delete("gimnasio-demo", "doc-1")
    results = store.search("gimnasio-demo", [0.0, 1.0, 0.0], top_k=5)

    assert len(results) == 1
    assert results[0][0].text == "Documento dos."


def test_top_k_limits_results(store):
    chunks = [make_chunk(f"Fragmento {i}.", i) for i in range(5)]
    vectors = [[float(i), 0.0, 0.0] for i in range(5)]
    store.add("gimnasio-demo", "doc-1", chunks, vectors)

    results = store.search("gimnasio-demo", [0.0, 0.0, 0.0], top_k=2)

    assert len(results) == 2


def test_none_metadata_survives_round_trip(store):
    chunk = make_chunk("Texto sin pagina.", 0, page_number=None, section=None)
    store.add("gimnasio-demo", "doc-1", [chunk], [[1.0, 0.0, 0.0]])

    results = store.search("gimnasio-demo", [1.0, 0.0, 0.0], top_k=1)

    assert results[0][0].page_number is None
    assert results[0][0].section is None


def test_search_on_empty_workspace_returns_empty_list(store):
    assert store.search("workspace-nuevo", [1.0, 0.0, 0.0], top_k=5) == []


def test_delete_does_not_cross_workspaces_with_same_document_id(store):
    store.add("gimnasio-demo", "tarifas", [make_chunk("Matricula 30 euros.", 0)], [[1.0, 0.0, 0.0]])
    store.add("academia-demo", "tarifas", [make_chunk("Matricula 50 euros.", 0)], [[1.0, 0.0, 0.0]])

    store.delete("gimnasio-demo", "tarifas")

    assert store.search("gimnasio-demo", [1.0, 0.0, 0.0], top_k=5) == []
    results = store.search("academia-demo", [1.0, 0.0, 0.0], top_k=5)
    assert len(results) == 1
    assert results[0][0].text == "Matricula 50 euros."


def test_add_replaces_stale_chunks_when_reindexing_with_fewer_chunks(store):
    store.add(
        "gimnasio-demo",
        "doc-1",
        [make_chunk("Version vieja, fragmento 0.", 0), make_chunk("Version vieja, fragmento 1.", 1)],
        [[1.0, 0.0, 0.0], [0.0, 1.0, 0.0]],
    )

    store.add("gimnasio-demo", "doc-1", [make_chunk("Version nueva, un solo fragmento.", 0)], [[1.0, 0.0, 0.0]])

    results = store.search("gimnasio-demo", [0.0, 1.0, 0.0], top_k=5)
    texts = [chunk.text for chunk, _ in results]
    assert "Version vieja, fragmento 1." not in texts
    assert texts == ["Version nueva, un solo fragmento."]
