import pytest
from fastapi.testclient import TestClient

from app.api.deps import get_chunker, get_db_connection, get_embedder, get_vector_store
from app.chunkers.paragraph import ParagraphChunker
from app.core.interfaces.embedder import Embedder
from app.main import app
from app.services.db import connect
from app.services.documents import DocumentRecord, get_document, upsert_document
from app.stores.chroma import ChromaVectorStore

_CONFIG = """
workspace: gimnasio-demo
modelo:
  proveedor: gemini
  nombre: gemini-test
embeddings:
  proveedor: local
  nombre: modelo-test
recuperacion: {}
mensaje_sin_respuesta: Sin informacion.
"""


class _FakeEmbedder(Embedder):
    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        return [[1.0, 0.0] for _ in texts]

    def embed_query(self, text: str) -> list[float]:
        return [1.0, 0.0]


@pytest.fixture
def doc_upload_client(tmp_path, monkeypatch):
    monkeypatch.setattr("app.core.config._workspaces_root", lambda: tmp_path)
    (tmp_path / "gimnasio-demo" / "docs").mkdir(parents=True)
    (tmp_path / "gimnasio-demo" / "config.yaml").write_text(_CONFIG, encoding="utf-8")

    conn = connect(":memory:")
    store = ChromaVectorStore(tmp_path / "chroma")
    app.dependency_overrides[get_db_connection] = lambda: conn
    app.dependency_overrides[get_chunker] = lambda: ParagraphChunker()
    app.dependency_overrides[get_embedder] = lambda: _FakeEmbedder()
    app.dependency_overrides[get_vector_store] = lambda: store

    yield TestClient(app), tmp_path, conn, store

    app.dependency_overrides.clear()


def test_upload_document_indexes_and_returns_record(doc_upload_client):
    client, root, _conn, store = doc_upload_client
    files = {"file": ("faq.md", b"# Horario\nAbrimos a las 9.", "text/markdown")}

    response = client.post("/workspaces/gimnasio-demo/documents", files=files)

    assert response.status_code == 201
    body = response.json()
    assert body["id"] == "faq"
    assert body["estado"] == "INDEXED"
    assert (root / "gimnasio-demo" / "docs" / "faq.md").is_file()
    assert len(store.search("gimnasio-demo", [1.0, 0.0], top_k=10)) > 0


def test_upload_document_rejects_unsupported_extension(doc_upload_client):
    client, *_ = doc_upload_client
    files = {"file": ("nota.rtf", b"contenido", "application/rtf")}

    response = client.post("/workspaces/gimnasio-demo/documents", files=files)

    assert response.status_code == 400


def test_upload_document_blocks_path_traversal_in_filename(doc_upload_client):
    client, root, *_ = doc_upload_client
    files = {"file": ("../../fuera.md", b"# x\ncontenido", "text/markdown")}

    response = client.post("/workspaces/gimnasio-demo/documents", files=files)

    assert response.status_code == 201
    assert not (root / "fuera.md").exists()
    assert (root / "gimnasio-demo" / "docs" / "fuera.md").is_file()


def test_upload_document_404_for_unknown_workspace(doc_upload_client):
    client, *_ = doc_upload_client
    files = {"file": ("faq.md", b"# Horario\nAbrimos a las 9.", "text/markdown")}

    response = client.post("/workspaces/no-existe/documents", files=files)

    assert response.status_code == 404


def test_get_document_content_returns_file_with_correct_type(doc_upload_client):
    client, *_ = doc_upload_client
    files = {"file": ("faq.md", b"# Horario\nAbrimos a las 9.", "text/markdown")}
    client.post("/workspaces/gimnasio-demo/documents", files=files)

    response = client.get("/workspaces/gimnasio-demo/documents/faq/contenido")

    assert response.status_code == 200
    assert response.headers["content-type"].startswith("text/markdown")
    assert response.content == b"# Horario\nAbrimos a las 9."
    # inline, not attachment: the frontend previews it, it must not force a download.
    assert response.headers["content-disposition"].startswith("inline")


def test_get_document_content_404_when_missing(doc_upload_client):
    client, *_ = doc_upload_client

    response = client.get("/workspaces/gimnasio-demo/documents/no-existe/contenido")

    assert response.status_code == 404


def test_get_document_content_404_for_unknown_workspace(doc_upload_client):
    client, *_ = doc_upload_client

    response = client.get("/workspaces/no-existe/documents/faq/contenido")

    assert response.status_code == 404


def test_delete_document_removes_file_db_row_and_vectors(doc_upload_client):
    client, root, conn, store = doc_upload_client
    files = {"file": ("faq.md", b"# Horario\nAbrimos a las 9.", "text/markdown")}
    client.post("/workspaces/gimnasio-demo/documents", files=files)

    response = client.delete("/workspaces/gimnasio-demo/documents/faq")

    assert response.status_code == 204
    assert get_document(conn, "gimnasio-demo", "faq") is None
    assert not (root / "gimnasio-demo" / "docs" / "faq.md").exists()
    assert store.search("gimnasio-demo", [1.0, 0.0], top_k=10) == []


def test_delete_document_404_when_missing(doc_upload_client):
    client, *_ = doc_upload_client

    response = client.delete("/workspaces/gimnasio-demo/documents/no-existe")

    assert response.status_code == 404


def test_delete_document_404_for_unknown_workspace(doc_upload_client):
    client, *_ = doc_upload_client

    response = client.delete("/workspaces/no-existe/documents/faq")

    assert response.status_code == 404


@pytest.fixture
def client_with_db():
    conn = connect(":memory:")
    upsert_document(
        conn,
        DocumentRecord(
            id="tarifas",
            workspace_id="gimnasio-demo",
            nombre="tarifas.pdf",
            hash="abc123",
            paginas=1,
            estado="INDEXED",
            fecha="2026-11-23T00:00:00+00:00",
        ),
    )
    app.dependency_overrides[get_db_connection] = lambda: conn
    yield TestClient(app)
    app.dependency_overrides.clear()


def test_list_documents_returns_records(client_with_db):
    response = client_with_db.get("/workspaces/gimnasio-demo/documents")

    assert response.status_code == 200
    body = response.json()
    assert len(body) == 1
    assert body[0]["id"] == "tarifas"
    assert body[0]["estado"] == "INDEXED"


def test_list_documents_404_for_unknown_workspace(client_with_db):
    response = client_with_db.get("/workspaces/no-existe/documents")

    assert response.status_code == 404
