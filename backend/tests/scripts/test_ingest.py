import shutil
from pathlib import Path

import pytest

from app.chunkers.paragraph import ParagraphChunker
from app.core.config import WorkspaceNotFoundError
from app.core.interfaces.embedder import Embedder
from app.loaders.text import TextLoader
from app.services.db import connect
from app.services.documents import list_documents
from app.services.workspaces import get_workspace
from app.stores.chroma import ChromaVectorStore
from scripts import ingest

FIXTURES = Path(__file__).parent.parent / "fixtures"

_CONFIG = """
workspace: {workspace}
modelo:
  proveedor: gemini
  nombre: gemini-test
embeddings:
  proveedor: local
  nombre: modelo-test
recuperacion:
  tamano_fragmento: {size}
  solape: {overlap}
mensaje_sin_respuesta: Sin informacion.
"""


class _FakeEmbedder(Embedder):
    def __init__(self) -> None:
        self.embed_documents_calls = 0

    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        self.embed_documents_calls += 1
        return [[float(len(text)), 1.0] for text in texts]

    def embed_query(self, text: str) -> list[float]:
        return [float(len(text)), 1.0]


def _make_workspace(root: Path, workspace_id: str, size: int = 800, overlap: int = 100, files=("sample.txt",)) -> Path:
    docs = root / workspace_id / "docs"
    docs.mkdir(parents=True)
    (root / workspace_id / "config.yaml").write_text(
        _CONFIG.format(workspace=workspace_id, size=size, overlap=overlap), encoding="utf-8"
    )
    for name in files:
        shutil.copy(FIXTURES / name, docs / name)
    return docs


@pytest.fixture
def workspaces_root(tmp_path, monkeypatch):
    root = tmp_path / "workspaces"
    root.mkdir()
    monkeypatch.setattr("app.core.config._workspaces_root", lambda: root)
    return root


@pytest.fixture
def store(tmp_path):
    return ChromaVectorStore(tmp_path / "chroma")


def test_run_ingestion_indexes_and_registers_workspace(workspaces_root, store):
    _make_workspace(workspaces_root, "alfa-demo", files=("sample.txt", "sample.pdf"))
    conn = connect(":memory:")

    summary = ingest.run_ingestion(["alfa-demo"], _FakeEmbedder(), store, conn)

    assert [item.workspace_id for item in summary] == ["alfa-demo"]
    assert all(result.chunks_indexed and result.error is None for result in summary[0].results)
    assert get_workspace(conn, "alfa-demo") is not None
    assert {record.estado for record in list_documents(conn, "alfa-demo")} == {"INDEXED"}
    assert not ingest.has_errors(summary)


def test_second_run_skips_unchanged_files_and_force_reindexes(workspaces_root, store):
    _make_workspace(workspaces_root, "alfa-demo")
    conn = connect(":memory:")
    embedder = _FakeEmbedder()

    ingest.run_ingestion(["alfa-demo"], embedder, store, conn)
    skipped = ingest.run_ingestion(["alfa-demo"], embedder, store, conn)
    forced = ingest.run_ingestion(["alfa-demo"], embedder, store, conn, force=True)

    assert skipped[0].results[0].chunks_indexed == 0
    assert forced[0].results[0].chunks_indexed > 0
    assert embedder.embed_documents_calls == 2


def test_chunking_parameters_come_from_workspace_config(workspaces_root, store):
    docs = _make_workspace(workspaces_root, "alfa-demo", size=60, overlap=10, files=())
    long_doc = docs / "largo.txt"
    long_doc.write_text("\n\n".join(f"Parrafo numero {i} con algo de texto." for i in range(20)), encoding="utf-8")
    conn = connect(":memory:")

    summary = ingest.run_ingestion(["alfa-demo"], _FakeEmbedder(), store, conn)

    pages = TextLoader().load(long_doc)
    expected = ParagraphChunker(60, 10).split(pages)
    assert summary[0].results[0].chunks_indexed == len(expected)
    assert len(expected) > len(ParagraphChunker().split(pages))


def test_invalid_workspace_is_rejected_before_indexing_anything(workspaces_root, store):
    _make_workspace(workspaces_root, "alfa-demo")
    conn = connect(":memory:")

    with pytest.raises(WorkspaceNotFoundError):
        ingest.run_ingestion(["alfa-demo", "no-existe"], _FakeEmbedder(), store, conn)

    assert store.search("alfa-demo", [1.0, 1.0], top_k=5) == []
    assert get_workspace(conn, "alfa-demo") is None


def test_unsupported_file_is_reported_as_error(workspaces_root, store):
    docs = _make_workspace(workspaces_root, "alfa-demo")
    (docs / "notas.rtf").write_bytes(b"contenido")
    conn = connect(":memory:")

    summary = ingest.run_ingestion(["alfa-demo"], _FakeEmbedder(), store, conn)

    assert ingest.has_errors(summary)


def test_workspaces_stay_isolated(workspaces_root, store):
    _make_workspace(workspaces_root, "alfa-demo", files=("sample.txt",))
    _make_workspace(workspaces_root, "beta-demo", files=("sample.md",))
    conn = connect(":memory:")

    ingest.run_ingestion(["alfa-demo", "beta-demo"], _FakeEmbedder(), store, conn)

    alfa_files = {chunk.file_name for chunk, _ in store.search("alfa-demo", [1.0, 1.0], top_k=50)}
    beta_files = {chunk.file_name for chunk, _ in store.search("beta-demo", [1.0, 1.0], top_k=50)}
    assert alfa_files == {"sample.txt"}
    assert beta_files == {"sample.md"}


def test_main_rejects_unknown_workspace_without_loading_the_embedder(workspaces_root, monkeypatch, capsys):
    def _fail(*args, **kwargs):
        raise AssertionError("the embedder must not be loaded for an invalid workspace")

    monkeypatch.setattr("app.embeddings.local.LocalEmbedder", _fail)

    assert ingest.main(["--workspace", "no-existe"]) == 1
    assert "no-existe" in capsys.readouterr().err


def test_main_requires_exactly_one_target():
    with pytest.raises(SystemExit):
        ingest.main([])
    with pytest.raises(SystemExit):
        ingest.main(["--all", "--workspace", "alfa-demo"])
