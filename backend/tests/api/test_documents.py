import pytest
from fastapi.testclient import TestClient

from app.api.deps import get_db_connection
from app.main import app
from app.services.db import connect
from app.services.documents import DocumentRecord, upsert_document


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
