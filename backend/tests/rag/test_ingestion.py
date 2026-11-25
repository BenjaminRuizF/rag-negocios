import shutil
from pathlib import Path

import pytest

from app.chunkers.paragraph import ParagraphChunker
from app.core.interfaces.embedder import Embedder
from app.loaders.pdf import PdfLoader
from app.rag.ingestion import ingest_document, ingest_workspace
from app.services.db import connect
from app.services.documents import get_document
from app.stores.chroma import ChromaVectorStore

FIXTURE = Path(__file__).parent.parent / "fixtures" / "sample.pdf"


class _FakeEmbedder(Embedder):
    def __init__(self) -> None:
        self.embed_documents_calls = 0

    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        self.embed_documents_calls += 1
        return [[float(len(text)), 0.0] for text in texts]

    def embed_query(self, text: str) -> list[float]:
        return [float(len(text)), 0.0]


def test_ingest_document_indexes_and_returns_chunk_count(tmp_path):
    chunker = ParagraphChunker()
    embedder = _FakeEmbedder()
    store = ChromaVectorStore(tmp_path / "chroma")
    conn = connect(":memory:")

    count = ingest_document("gimnasio-demo", "sample", FIXTURE, chunker, embedder, store, conn)

    expected_chunks = chunker.split(PdfLoader().load(FIXTURE))
    assert count == len(expected_chunks)

    results = store.search("gimnasio-demo", embedder.embed_query("prueba"), top_k=10)
    assert len(results) == count
    assert any("prueba" in chunk.text.lower() for chunk, _ in results)


def test_ingest_document_persists_indexed_state_with_hash(tmp_path):
    store = ChromaVectorStore(tmp_path / "chroma")
    conn = connect(":memory:")

    ingest_document("gimnasio-demo", "sample", FIXTURE, ParagraphChunker(), _FakeEmbedder(), store, conn)

    record = get_document(conn, "gimnasio-demo", "sample")
    assert record is not None
    assert record.estado == "INDEXED"
    assert record.hash
    assert record.paginas == 2


def test_ingest_document_skips_unchanged_file_on_second_call(tmp_path):
    store = ChromaVectorStore(tmp_path / "chroma")
    conn = connect(":memory:")
    embedder = _FakeEmbedder()

    first = ingest_document("gimnasio-demo", "sample", FIXTURE, ParagraphChunker(), embedder, store, conn)
    assert embedder.embed_documents_calls == 1

    second = ingest_document("gimnasio-demo", "sample", FIXTURE, ParagraphChunker(), embedder, store, conn)

    assert second == 0
    assert embedder.embed_documents_calls == 1  # no se volvio a llamar al embedder
    assert first > 0


def test_ingest_document_reindexes_when_content_changes(tmp_path):
    import pypdf

    changed = tmp_path / "sample.pdf"
    shutil.copy(FIXTURE, changed)
    store = ChromaVectorStore(tmp_path / "chroma")
    conn = connect(":memory:")
    embedder = _FakeEmbedder()

    ingest_document("gimnasio-demo", "sample", changed, ParagraphChunker(), embedder, store, conn)
    assert embedder.embed_documents_calls == 1

    reader = pypdf.PdfReader(FIXTURE)
    writer = pypdf.PdfWriter()
    for page in reader.pages:
        writer.add_page(page)
    writer.add_blank_page(width=200, height=200)  # cambia el contenido/hash del fichero
    with open(changed, "wb") as f:
        writer.write(f)

    ingest_document("gimnasio-demo", "sample", changed, ParagraphChunker(), embedder, store, conn)

    assert embedder.embed_documents_calls == 2


def test_ingest_document_sets_error_state_with_detail_on_loader_failure(tmp_path):
    empty_pdf = tmp_path / "vacio.pdf"
    import pypdf

    writer = pypdf.PdfWriter()
    writer.add_blank_page(width=200, height=200)
    with open(empty_pdf, "wb") as f:
        writer.write(f)
    store = ChromaVectorStore(tmp_path / "chroma")
    conn = connect(":memory:")

    with pytest.raises(Exception):
        ingest_document("gimnasio-demo", "vacio", empty_pdf, ParagraphChunker(), _FakeEmbedder(), store, conn)

    record = get_document(conn, "gimnasio-demo", "vacio")
    assert record is not None
    assert record.estado == "ERROR"
    assert record.detalle_error


def test_ingest_document_tracks_state_independently_per_workspace(tmp_path):
    import pypdf

    other_content = tmp_path / "tarifas_academia.pdf"
    reader = pypdf.PdfReader(FIXTURE)
    writer = pypdf.PdfWriter()
    for page in reader.pages:
        writer.add_page(page)
    writer.add_blank_page(width=200, height=200)
    with open(other_content, "wb") as f:
        writer.write(f)

    store = ChromaVectorStore(tmp_path / "chroma")
    conn = connect(":memory:")
    embedder = _FakeEmbedder()

    ingest_document("gimnasio-demo", "tarifas", FIXTURE, ParagraphChunker(), embedder, store, conn)
    ingest_document("academia-demo", "tarifas", other_content, ParagraphChunker(), embedder, store, conn)

    assert embedder.embed_documents_calls == 2  # ninguna de las dos se salto por el hash de la otra

    gimnasio_record = get_document(conn, "gimnasio-demo", "tarifas")
    academia_record = get_document(conn, "academia-demo", "tarifas")
    assert gimnasio_record.hash != academia_record.hash
    assert gimnasio_record.estado == "INDEXED"
    assert academia_record.estado == "INDEXED"

    # reingestar cada uno sin cambios no debe volver a llamar al embedder
    ingest_document("gimnasio-demo", "tarifas", FIXTURE, ParagraphChunker(), embedder, store, conn)
    ingest_document("academia-demo", "tarifas", other_content, ParagraphChunker(), embedder, store, conn)
    assert embedder.embed_documents_calls == 2


class _BrokenEmbedder(_FakeEmbedder):
    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        raise RuntimeError("embedder crashed")


def test_ingest_document_sets_error_state_on_unexpected_failure(tmp_path):
    store = ChromaVectorStore(tmp_path / "chroma")
    conn = connect(":memory:")

    with pytest.raises(RuntimeError):
        ingest_document("gimnasio-demo", "sample", FIXTURE, ParagraphChunker(), _BrokenEmbedder(), store, conn)

    record = get_document(conn, "gimnasio-demo", "sample")
    assert record.estado == "ERROR"
    assert record.detalle_error == "Error interno durante la indexacion (RuntimeError)"
    assert "embedder crashed" not in record.detalle_error


def test_ingest_workspace_aborts_on_unexpected_failure(tmp_path):
    docs_dir = tmp_path / "docs"
    docs_dir.mkdir()
    shutil.copy(FIXTURE, docs_dir / "a.pdf")
    shutil.copy(FIXTURE, docs_dir / "b.pdf")
    store = ChromaVectorStore(tmp_path / "chroma")
    conn = connect(":memory:")

    with pytest.raises(RuntimeError):
        ingest_workspace("gimnasio-demo", docs_dir, ParagraphChunker(), _BrokenEmbedder(), store, conn)

    assert get_document(conn, "gimnasio-demo", "a").estado == "ERROR"
    assert get_document(conn, "gimnasio-demo", "b") is None


def test_ingest_document_force_reindexes_unchanged_file(tmp_path):
    store = ChromaVectorStore(tmp_path / "chroma")
    conn = connect(":memory:")
    embedder = _FakeEmbedder()

    ingest_document("gimnasio-demo", "sample", FIXTURE, ParagraphChunker(), embedder, store, conn)
    count = ingest_document("gimnasio-demo", "sample", FIXTURE, ParagraphChunker(), embedder, store, conn, force=True)

    assert count > 0
    assert embedder.embed_documents_calls == 2
    assert get_document(conn, "gimnasio-demo", "sample").estado == "INDEXED"


def test_ingest_document_propagates_unsupported_extension(tmp_path):
    unsupported = tmp_path / "documento.rtf"
    unsupported.write_bytes(b"contenido irrelevante")
    store = ChromaVectorStore(tmp_path / "chroma")
    conn = connect(":memory:")

    with pytest.raises(ValueError):
        ingest_document("gimnasio-demo", "documento", unsupported, ParagraphChunker(), _FakeEmbedder(), store, conn)


def test_ingest_workspace_skips_unsupported_files_without_aborting(tmp_path):
    docs_dir = tmp_path / "docs"
    docs_dir.mkdir()
    shutil.copy(FIXTURE, docs_dir / "sample.pdf")
    (docs_dir / "otro.rtf").write_bytes(b"contenido irrelevante")
    store = ChromaVectorStore(tmp_path / "chroma")
    conn = connect(":memory:")

    results = ingest_workspace("gimnasio-demo", docs_dir, ParagraphChunker(), _FakeEmbedder(), store, conn)

    by_name = {result.file_name: result for result in results}
    assert by_name["sample.pdf"].chunks_indexed is not None
    assert by_name["sample.pdf"].chunks_indexed > 0
    assert by_name["sample.pdf"].error is None
    assert by_name["otro.rtf"].chunks_indexed is None
    assert by_name["otro.rtf"].error is not None


def test_ingest_workspace_returns_one_result_per_file(tmp_path):
    docs_dir = tmp_path / "docs"
    docs_dir.mkdir()
    shutil.copy(FIXTURE, docs_dir / "a.pdf")
    shutil.copy(FIXTURE, docs_dir / "b.pdf")
    (docs_dir / "c.rtf").write_bytes(b"x")
    store = ChromaVectorStore(tmp_path / "chroma")
    conn = connect(":memory:")

    results = ingest_workspace("gimnasio-demo", docs_dir, ParagraphChunker(), _FakeEmbedder(), store, conn)

    assert [result.file_name for result in results] == ["a.pdf", "b.pdf", "c.rtf"]
