import shutil
from pathlib import Path

import pytest

from app.chunkers.paragraph import ParagraphChunker
from app.core.interfaces.embedder import Embedder
from app.loaders.pdf import PdfLoader
from app.rag.ingestion import ingest_document, ingest_workspace
from app.stores.chroma import ChromaVectorStore

FIXTURE = Path(__file__).parent.parent / "fixtures" / "sample.pdf"


class _FakeEmbedder(Embedder):
    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        return [[float(len(text)), 0.0] for text in texts]

    def embed_query(self, text: str) -> list[float]:
        return [float(len(text)), 0.0]


def test_ingest_document_indexes_and_returns_chunk_count(tmp_path):
    chunker = ParagraphChunker()
    embedder = _FakeEmbedder()
    store = ChromaVectorStore(tmp_path / "chroma")

    count = ingest_document("gimnasio-demo", "sample", FIXTURE, chunker, embedder, store)

    expected_chunks = chunker.split(PdfLoader().load(FIXTURE))
    assert count == len(expected_chunks)

    results = store.search("gimnasio-demo", embedder.embed_query("prueba"), top_k=10)
    assert len(results) == count
    assert any("prueba" in chunk.text.lower() for chunk, _ in results)


def test_ingest_document_propagates_unsupported_extension(tmp_path):
    unsupported = tmp_path / "documento.docx"
    unsupported.write_bytes(b"contenido irrelevante")
    store = ChromaVectorStore(tmp_path / "chroma")

    with pytest.raises(ValueError):
        ingest_document("gimnasio-demo", "documento", unsupported, ParagraphChunker(), _FakeEmbedder(), store)


def test_ingest_workspace_skips_unsupported_files_without_aborting(tmp_path):
    docs_dir = tmp_path / "docs"
    docs_dir.mkdir()
    shutil.copy(FIXTURE, docs_dir / "sample.pdf")
    (docs_dir / "otro.docx").write_bytes(b"contenido irrelevante")
    store = ChromaVectorStore(tmp_path / "chroma")

    results = ingest_workspace("gimnasio-demo", docs_dir, ParagraphChunker(), _FakeEmbedder(), store)

    by_name = {result.file_name: result for result in results}
    assert by_name["sample.pdf"].chunks_indexed is not None
    assert by_name["sample.pdf"].chunks_indexed > 0
    assert by_name["sample.pdf"].error is None
    assert by_name["otro.docx"].chunks_indexed is None
    assert by_name["otro.docx"].error is not None


def test_ingest_workspace_returns_one_result_per_file(tmp_path):
    docs_dir = tmp_path / "docs"
    docs_dir.mkdir()
    shutil.copy(FIXTURE, docs_dir / "a.pdf")
    shutil.copy(FIXTURE, docs_dir / "b.pdf")
    (docs_dir / "c.docx").write_bytes(b"x")
    store = ChromaVectorStore(tmp_path / "chroma")

    results = ingest_workspace("gimnasio-demo", docs_dir, ParagraphChunker(), _FakeEmbedder(), store)

    assert [result.file_name for result in results] == ["a.pdf", "b.pdf", "c.docx"]
